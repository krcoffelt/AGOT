"""The ground, rocks, grass and wrack of Gullmarch Strand. Original designs; rock detail starts from a CC0 Poly Haven photo.

  python landscape.py <Art dir> [ground] [props] [field]

ground: seamless PBR sets, DirectX normals. Each has BaseColor, Normal and ARH (R occlusion, G roughness, B height, for
        blending one ground into another by height).
props:  static pieces with levels of detail, origins on the sand.
field:  strand_field.png, 2400 x 1600 m at 1 m a pixel (R turf, G shingle, B trodden, A pools), and scatter.json.
"""
import sys, os, json, math
from kit import *
from scipy.ndimage import gaussian_filter
import props
from PIL import Image, ImageDraw

to8 = lambda x: (x.clip(0, 1) * 255 + .5).astype(np.uint8); srgb = lambda x: np.where(x < .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055); unsrgb = lambda x: np.where(x < .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
SZ = 2048; HERE = os.path.dirname(os.path.abspath(__file__))
def tn(f, ax=1., seed=0, sz=None, slope=1.7):
    """Seamless noise with features of about 1/f of the tile, mean .5."""
    sz = sz or SZ; r = np.random.default_rng(seed); F = np.fft.rfft2(r.normal(size=(sz, sz)).astype(np.float32)); ky = np.fft.fftfreq(sz)[:, None] * sz; kx = np.fft.rfftfreq(sz)[None] * sz; k = np.hypot(kx, ky * ax); z = np.fft.irfft2(F * np.where(k > 0, 1 / np.maximum(k, f) ** slope, 0) * (k > f * .4), s=(sz, sz)); return ((z / z.std()) * .16 + .5).astype(np.float32)
blur = lambda a, s: gaussian_filter(a, s, mode='wrap')

def save(out, name, c, h, ro, metres, ao=None, flat=None):
    """h in metres over a tile `metres` wide. flat marks standing water."""
    d = metres / SZ; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d); gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d)
    if flat is not None: gx, gy = gx * (1 - flat), gy * (1 - flat)
    n = nrm(np.stack([-gx, -gy, np.ones_like(h)], -1)); hn = (h - h.min()) / (h.max() - h.min()); a = np.clip(1 - 6 * (blur(h, 10) - h).clip(0) / max(h.std(), 1e-6) * .10 - .10 * (blur(h, 40) - h).clip(0) / max(h.std(), 1e-6), .25, 1) if ao is None else ao; T = os.path.join(out, 'Textures'); os.makedirs(T, exist_ok=True)
    for s, i, q in (('BaseColor', to8(srgb(c)), 93), ('Normal', to8(n * .5 + .5), 94), ('ARH', to8(np.stack([a, ro, hn], -1)), 92)): open(f'{T}/T_{name}_{s}.jpg', 'wb').write(img_bytes(i, q))
    print(name, round(float(np.hypot(gx, gy).mean()), 3), flush=True)

def grid(): return np.meshgrid(np.arange(SZ, dtype=np.float32) / SZ, np.arange(SZ, dtype=np.float32) / SZ, indexing='ij')
def scatter_discs(n, r0, r1, seed, ell=.35):
    """Domed discs dropped over a seamless tile. Returns height 0..1, the winner's number, and distance to its edge."""
    r = np.random.default_rng(seed); H = np.zeros((SZ, SZ), np.float32); I = np.full((SZ, SZ), -1, np.int32); E = np.zeros((SZ, SZ), np.float32)
    for i in range(n):
        R = (r0 * (r1 / r0) ** (r.random() ** 2.2)) * SZ; cx, cy = r.uniform(0, SZ, 2); a = r.uniform(0, np.pi); q = 1 - r.uniform(0, ell); w = int(R) + 2; yy, xx = np.mgrid[-w:w + 1, -w:w + 1]; u = xx * math.cos(a) + yy * math.sin(a); v = (-xx * math.sin(a) + yy * math.cos(a)) / q; p = r.uniform(2.0, 3.0); d = (np.abs(u / R) ** p + np.abs(v / R) ** p) ** (1 / p); m = d < 1; z = np.sqrt((1 - d ** 2).clip(0)) * R / (r1 * SZ) * r.uniform(.7, 1) + r.uniform(0, .25); iy, ix = (yy[m] + int(cy)) % SZ, (xx[m] + int(cx)) % SZ; z = z[m]; t = z > H[iy, ix]; H[iy[t], ix[t]] = z[t]; I[iy[t], ix[t]] = i; E[iy[t], ix[t]] = (1 - d[m])[t]
    return H, I, E

def shells(c, h, ro, n, r0, r1, seed):
    H, I, E = scatter_discs(n, r0, r1, seed, .45); r = np.random.default_rng(seed + 1); pal = np.array([(.52, .47, .40), (.40, .34, .28), (.16, .14, .135), (.34, .20, .14), (.60, .56, .50)]); k = I >= 0; col = pal[r.integers(0, 5, n)][I] * r.uniform(.7, 1.1, n)[I][..., None]; rib = .5 + .5 * np.sin(E * 40); c = np.where(k[..., None], col * mix(.7, 1.05, rib)[..., None] * mix(.35, 1, sstep(0, .25, E))[..., None], c * mix(.72, 1, sstep(0, 1, 1 - blur(k.astype(np.float32), 3)))[..., None]); return c, h + np.where(k, H * .010, 0), np.where(k, .45, ro)

def tidal(out):
    """Wet rippled flat, 4 m: ripples that fork and die out, water standing in the troughs, worm casts and shell."""
    y, x = grid(); w1, w2, big, fine, grit = tn(3, seed=1), tn(7, seed=2), tn(2, seed=3), tn(60, seed=4), tn(350, seed=5, slope=1.0); w1, w2 = [(lambda q: (q - .5) / q.std() * .16 + .5)(blur(w, b)) for w, b in ((w1, 90), (w2, 45))]; ph = 2 * np.pi * (46 * y + 6 * (w1 - .5) * 2 + 2.0 * (w2 - .5) * 2); s = np.sin(ph + .55 * np.sin(ph)); amp = mix(.35, 1, sstep(.30, .55, big)) * (.8 + .5 * (tn(9, seed=9) - .5)); h = .0075 * s * amp + .010 * (big - .5) + .0014 * (fine - .5) + .0006 * (grit - .5); lvl = -.0032 + .006 * (tn(4, seed=8) - .5); pool = sstep(.0012, -.0004, h - .010 * (big - .5) - lvl)
    c = mix(A(.150, .118, .082), A(.262, .212, .152), sat(.5 + .5 * s * amp + .7 * (fine - .5))[..., None]) * mix(.82, 1.18, grit)[..., None] * mix(.8, 1.15, big)[..., None]; dark = sstep(.60, .72, tn(14, ax=2.5, seed=6)) * sat(-s); c = mix(c, A(.058, .050, .042), (.65 * dark)[..., None]); c *= mix(1, .62, pool)[..., None]; ro = mix(.46, .07, pool) + .10 * (fine - .5)
    H, I, E = scatter_discs(260, .004, .011, 7, .3); coil = (I >= 0) * sat(H * 1.4); h = h + .009 * coil * (.6 + .4 * np.sin(E * 26 + tn(40, seed=11) * 20)); c = np.where((I >= 0)[..., None], c * .9, c); c, h, ro = shells(c, h, ro, 420, .0016, .0065, 21); save(out, 'TidalSand', c, h, ro.clip(.05, 1), 4., flat=pool * .93)

def dry(out):
    """Dry upper beach, 4 m: soft wind ripples, blown sand, shell and scraps."""
    y, x = grid(); a, b, big, fine, grit = tn(4, seed=31), tn(9, seed=32), tn(2.5, seed=33), tn(40, seed=34), tn(420, seed=35, slope=.8); a, b = [(lambda q: (q - .5) / q.std() * .16 + .5)(blur(w, k)) for w, k in ((a, 90), (b, 45))]; ph = 2 * np.pi * (34 * y + 4 * (a - .5) * 2 + 1.4 * (b - .5) * 2); s = np.sin(ph) * sstep(.36, .60, big); dent, I, E = scatter_discs(520, .010, .032, 36, .5); h = .0045 * s + .020 * (big - .5) + .006 * (fine - .5) + .0016 * (grit - .5) - .012 * blur(dent, 4); c = mix(A(.36, .285, .195), A(.52, .425, .305), sat(.5 + .35 * s + 1.6 * (fine - .5))[..., None]) * mix(.78, 1.22, grit)[..., None]; c *= mix(.84, 1.08, big)[..., None]; ro = np.full_like(h, .94); c, h, ro = shells(c, h, ro, 900, .0010, .0050, 41); H, I, E = scatter_discs(150, .002, .012, 47, .9); k = I >= 0; c[k] = (A(.10, .075, .045) * mix(.6, 1.4, fine)[..., None])[k]; h = h + .008 * H; save(out, 'DrySand', c, h, ro, 4.)

def trodden(out):
    """Sand churned to mud by thousands of boots, 4 m: overlapping prints, pushed-up rims, brown water in the heels."""
    r = np.random.default_rng(5); h = .030 * (tn(4, seed=51) - .5) + .012 * (tn(26, seed=52) - .5); n = 420
    for i in range(n):
        L = r.uniform(.135, .155); a = r.normal(0, .55) + (np.pi if r.random() < .5 else 0); cx, cy = r.uniform(0, 4, 2); w = int(.22 / 4 * SZ); yy, xx = np.mgrid[-w:w + 1, -w:w + 1] * 4. / SZ; u = xx * math.cos(a) + yy * math.sin(a); v = -xx * math.sin(a) + yy * math.cos(a); side = 1 if i % 2 else -1; bend = .012 * side * np.cos(u / L * 1.4); wd = np.where(u > 0, .050, .036) - .010 * np.abs(u / L) ** 3; wd = wd * np.sqrt((1 - np.abs(u / L) ** 5).clip(0, 1)); d = np.maximum(np.abs(u) - L, np.abs(v - bend) - wd) - .004 * np.sin(u * 55); dep = r.uniform(.012, .034); iy, ix = (yy * SZ / 4 + int(cy / 4 * SZ)).astype(int) % SZ, (xx * SZ / 4 + int(cx / 4 * SZ)).astype(int) % SZ; cur = h[iy, ix]; ins = sstep(.006, -.010, d); base = cur.mean(); heel = .006 * sstep(-L * .3, -L * .8, u); h[iy, ix] = cur * (1 - ins) + (base * .4 + cur * .25 - dep - heel) * ins + .45 * dep * np.exp(-((d - .013) / .012) ** 2)
    f, g = tn(70, seed=53), tn(380, seed=54, slope=.9); h = blur(h, 1.2) + .007 * (f - .5) + .0018 * (g - .5); lvl = np.quantile(h, .13) + .010 * (tn(3, seed=55) - .5); pool = sstep(.0015, -.0015, h - lvl); hh = sat((h - np.quantile(h, .03)) / (np.quantile(h, .97) - np.quantile(h, .03))); c = mix(A(.062, .046, .030), A(.215, .165, .110), (.25 + .75 * blur(hh, 2.5))[..., None]) * mix(.75, 1.25, f)[..., None] * mix(.86, 1.14, g)[..., None]; c = mix(c, A(.075, .058, .038), (.8 * pool)[..., None]); ro = mix(mix(.42, .85, hh), .06, pool); save(out, 'TroddenMud', c, np.maximum(h, lvl), ro, 4., flat=pool * .95)

def shingle(out):
    """Sea-rounded pebbles in coarse sand, 2 m."""
    r = np.random.default_rng(6); n = 5200; H, I, E = scatter_discs(n, .006, .034, 61, .45); f, g, m = tn(50, seed=62), tn(300, seed=63, slope=.9), tn(24, ax=5, seed=64); pal = np.array([(.20, .195, .19), (.30, .285, .26), (.12, .125, .13), (.33, .26, .19), (.44, .42, .38), (.17, .155, .15), (.24, .17, .14)]); k = I >= 0; idx = r.integers(0, len(pal), n); tone = r.uniform(.65, 1.2, n); vein = sstep(.62, .68, m) * (r.random(n)[I] < .25); c = pal[idx][I] * tone[I][..., None] * mix(.75, 1.25, f)[..., None] * mix(.88, 1.12, g)[..., None]; c = mix(c, A(.55, .53, .49), (.7 * vein)[..., None]); sand = A(.24, .19, .13) * mix(.6, 1.3, f)[..., None]; c = np.where(k[..., None], c, sand) * mix(.38, 1, np.where(k, sstep(0, .30, E), .75))[..., None]; h = np.where(k, .030 * H, .004 * f) + .0006 * g; save(out, 'Shingle', c, h, np.where(k, .52 + .25 * (f - .5), .9), 2.)

def turf(out):
    """Salt-bitten turf, 3 m: blades laid down one over another, dead grass among the green."""
    r = np.random.default_rng(8); n = 46000; S = SZ; ci = Image.new('RGB', (S, S), tuple(to8(srgb(A(.055, .042, .026))).tolist())); hi = Image.new('L', (S, S), 18); dc, dh = ImageDraw.Draw(ci), ImageDraw.Draw(hi); lay = tn(5, seed=71); dead = tn(6, seed=72); g0, g1, d0, d1 = A(.055, .085, .022), A(.135, .165, .050), A(.23, .185, .085), A(.36, .30, .165)
    for i in range(n):
        t = i / n; x, y = r.uniform(0, S, 2); q = lay[int(y), int(x)]; a = q * 11 + r.normal(0, .75); L = r.uniform(26, 78); b = r.normal(0, .5); P = [(x + L * s * math.cos(a + b * s), y + L * s * math.sin(a + b * s)) for s in (0, .35, .7, 1)]; dd = r.random() < sat((dead[int(y), int(x)] - .38) * 3) * .8 + .08; col = (mix(d0, d1, r.random()) if dd else mix(g0, g1, r.random())) * (.45 + .75 * t); cs = tuple(to8(srgb(col)).tolist()); z = int(30 + 200 * t + r.uniform(0, 25)); wd = int(r.integers(2, 5))
        for ox in ((0, S, -S) if x < 80 or x > S - 80 else (0,)):
            for oy in ((0, S, -S) if y < 80 or y > S - 80 else (0,)): pts = [(u + ox, v + oy) for u, v in P]; dc.line(pts, cs, wd); dh.line(pts, z, wd)
    c = unsrgb(np.asarray(ci, np.float32) / 255); h = np.asarray(hi, np.float32) / 255; h = blur(h, .9) * .022 + .025 * tn(5, seed=74); c *= mix(.8, 1.2, tn(3, seed=75))[..., None]; save(out, 'SaltTurf', c, h, np.full_like(h, .80), 3.)

def rock(out):
    """Sea cliff rock, 4 m, from a CC0 photo by Poly Haven, cooled and salt-stained."""
    D = os.path.join(HERE, '../../public/textures/rock_face_03/'); im = lambda n: np.asarray(Image.open(D + n).convert('RGB').resize((SZ, SZ), Image.LANCZOS), np.float32) / 255; c = unsrgb(im('diff.jpg')); L = c.mean(-1, keepdims=True); c = mix(L * A(.98, .97, .95), c, .35) * .92; n = im('nor.jpg') * 2 - 1; n[..., 1] *= -1; h = im('disp.jpg')[..., 0]; st = sstep(.58, .74, tn(5, ax=.3, seed=81)); c = mix(c, A(.46, .45, .42), (.35 * st)[..., None]); ao = im('ao.jpg')[..., 0]; T = os.path.join(out, 'Textures'); ro = np.clip(.78 + .3 * (tn(30, seed=82) - .5), .5, 1)
    for s, i, q in (('BaseColor', to8(srgb(c)), 93), ('Normal', to8(nrm(n) * .5 + .5), 94), ('ORM', to8(np.stack([ao, ro, 0 * ro], -1)), 92), ('ARH', to8(np.stack([ao, ro, h], -1)), 92)): open(f'{T}/T_CliffRock_{s}.jpg', 'wb').write(img_bytes(i, q))
    print('CliffRock', flush=True)


# ------------------------------------------------------------------ growing and washed-up things: one alpha-masked atlas
CELLS = dict(marram=(0, 0, .5, .5), marram_dry=(.5, 0, .5, .5), samphire=(0, .5, .25, .5), weed=(.25, .5, .5, .5), feather=(.75, .5, .25, .5))
def foliage(out):
    S = 2048; im = np.zeros((S, S, 4), np.float32); nz = np.zeros((S, S), np.float32); r = np.random.default_rng(12)
    def stroke(cell, pts, wid, col, z):
        x0, y0, w, h = [v * S for v in CELLS[cell]]; P = catmull(np.array(pts, float), 14); T = nrm(np.gradient(P * [w, h], axis=0)); s = np.linspace(0, 1, len(P)); W = wid(s) if callable(wid) else np.full(len(P), wid); I2 = Image.new('L', (int(w), int(h)), 0); d = ImageDraw.Draw(I2); q = P * [w, h]; nn = np.stack([-T[:, 1], T[:, 0]], 1) * W[:, None]; d.polygon([tuple(v) for v in np.r_[q + nn, (q - nn)[::-1]]], 255); a = np.asarray(I2, np.float32) / 255; yy, xx = np.nonzero(a); 
        if not len(yy): return
        t = cKDTree(q); dd, ix = t.query(np.c_[xx, yy]); side = ((np.c_[xx, yy] - q[ix]) * np.stack([-T[ix, 1], T[ix, 0]], 1)).sum(1) / np.maximum(W[ix], 1); sh = mix(.62, 1.12, .5 + .5 * side) * mix(.55, 1.1, s[ix]) * (1 - .25 * (np.abs(side) < .14)); X, Y = xx + int(x0), yy + int(y0); im[Y, X, :3] = A(*col) * sh[:, None]; im[Y, X, 3] = 1; nz[Y, X] = z + .5 - .5 * side ** 2
    for cell, pal, n in (('marram', ((.105, .135, .045), (.16, .18, .070), (.24, .21, .095)), 78), ('marram_dry', ((.33, .27, .14), (.42, .35, .20), (.20, .19, .085)), 62)):
        for i in range(n): x = r.normal(.5, .10); lean = r.normal(0, .26) + (x - .5) * 1.2; H = r.uniform(.50, .97); col = np.array(pal[r.integers(3)]) * r.uniform(.6, 1.15); stroke(cell, [(x, 1.0), (x + lean * .18, 1 - H * .45), (np.clip(x + lean * .55, .03, .97), 1 - H * .85), (np.clip(x + lean * 1.0, .02, .98), 1 - H * (1 - .22 * abs(lean) * 2))], lambda s: 7.0 * (1 - s) ** .55 + .8, col, i / n * 3)
    for i in range(34):
        x = r.normal(.5, .16); H = r.uniform(.25, .62); col = mix(A(.075, .13, .030), A(.30, .075, .035), r.random() ** 2 * .8)
        stroke('samphire', [(x, 1), (x + r.normal(0, .04), 1 - H * .5), (x + r.normal(0, .08), 1 - H)], lambda s: 11 * (1 - .5 * s), col, i / 11)
        for _ in range(4): t = r.uniform(.3, .9); y = 1 - H * t; d = r.choice((-1, 1)); stroke('samphire', [(x, y), (np.clip(x + d * .07, .03, .97), y - .05), (np.clip(x + d * .10, .02, .98), y - .16)], lambda s: 8 * (1 - .5 * s), col * 1.1, i / 11)
    for i in range(64):
        x, y = r.uniform(.06, .94), r.uniform(.06, .94); a = r.uniform(0, 6.28); P = [(x, y)]; [(P.append((np.clip(P[-1][0] + .13 * math.cos(a), .02, .98), np.clip(P[-1][1] + .13 * math.sin(a), .02, .98))), a := a + r.normal(0, .8)) for _ in range(4)]; w = r.uniform(5, 17); col = np.array(((.060, .048, .016), (.10, .070, .022), (.040, .050, .018), (.13, .10, .045))[r.integers(4)]) * r.uniform(.6, 1.2); stroke('weed', P, lambda s, w=w: w * (1 + .35 * np.sin(s * 30)) * (1 - .6 * s), col, i / 20)
    stroke('feather', [(.5, 1), (.5, .5), (.47, .02)], lambda s: 62 * np.sin(np.pi * np.clip(s * .92 + .05, 0, 1)) ** .6 * (s > .12) + 4, (.03, .031, .038), 1)
    m = im[..., 3] > .5; rgb = kit_fill(im[..., :3], m); h = gaussian_filter(kit_fill(nz[..., None], m)[..., 0], .8) * 3; gy, gx = np.gradient(h); n = nrm(np.stack([-gx.clip(-1, 1), -gy.clip(-1, 1), np.ones_like(h)], -1)); T = os.path.join(out, 'Textures'); open(f'{T}/T_Foliage_BaseColor.png', 'wb').write(img_bytes(to8(np.concatenate([srgb(rgb), im[..., 3:]], -1)), fmt='PNG')); open(f'{T}/T_Foliage_Normal.jpg', 'wb').write(img_bytes(to8(n * .5 + .5), 93)); print('Foliage', flush=True); return srgb(rgb), im[..., 3]
kit_fill = fill

def cards(kind, n, size, seed, flat=False):
    """Crossed, bent cards from the foliage atlas; shade in vertex colour falls to the roots."""
    r = np.random.default_rng(seed); M = Mesh(); cols = []; u0, v0, uw, vh = CELLS[kind]
    for i in range(n):
        a = i / n * np.pi * 2 + r.normal(0, .35); s = size * r.uniform(.72, 1.15); off = A(r.normal(0, .18), 0, r.normal(0, .18)) * size; d = A(math.cos(a), 0, math.sin(a)); f = A(-d[2], 0, d[0]); K = 4
        if flat: P = [off * 2 + d * (x - .5) * s * 1.7 + f * (t - .5) * s * 1.3 + A(0, .012 + .05 * r.random() + .035 * math.sin(3 * t + i) * (x + .3), 0) for t in np.linspace(0, 1, K) for x in (0, .5, 1)]; nx = 3; up = 1.
        else: lean = r.uniform(.05, .45); P = [off + d * (x - .5) * s + f * lean * s * t * t + A(0, s * t * (1 - .15 * t * lean) - .02, 0) for t in np.linspace(0, 1, K) for x in (0, 1)]; nx = 2; up = .75
        P = np.array(P); t = np.repeat(np.linspace(0, 1, K), nx); x = np.tile(np.linspace(0, 1, nx), K); N = np.tile(nrm(A(0, up, 0) + f * .35), (len(P), 1)); N = nrm(N + P * [.6, 0, .6] / size * .6); j, k = np.meshgrid(np.arange(K - 1), np.arange(nx - 1), indexing='ij'); o = (j * nx + k).ravel(); F = np.concatenate([np.stack([o, o + 1, o + nx], 1), np.stack([o + 1, o + nx + 1, o + nx], 1)]); M.add(P, N, np.stack([u0 + .004 + x * (uw - .008), v0 + .004 + (1 - t) * (vh - .008)], 1), F, 0); cols.append(np.ones((len(P), 3)) * (.75 if flat else 1) * mix(.38 if not flat else .8, 1, t)[:, None] * r.uniform(.8, 1.1))
    M.color = np.concatenate(cols); return M

def join(*ms):
    M = Mesh(); col = []
    for m in ms: p, n, uv, j, w, f = m.arrays(); M.add(p, n, uv, f, 0); col.append(m.color)
    M.color = np.concatenate(col); return M

# ------------------------------------------------------------------ rock
def boulder(seed, R, vox, stack=0):
    r = np.random.default_rng(seed); e = A(*r.uniform(.75, 1.25, 3)) * R * A(1, .72, 1); V = Volume(-e * 1.5 - A(0, .1, 0), e * 1.5, vox); V.ell((0, 0, 0), e, .1); g = np.stack(np.meshgrid(*[V.lo[i] + V.vox * np.arange(V.n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    for _ in range(9): n = nrm(r.normal(size=3) * [1, .8, 1]); d = (g @ n) - R * r.uniform(.55, .85) * np.linalg.norm(e / R * n); V.d = np.maximum(V.d, d.reshape(V.n) + .0).astype(np.float32)
    bed = (g[:, 1] + .18 * g[:, 0]) / R; n1, n2, n3 = noise(g / R + seed, 1.1, 3), noise(g / R + seed, 4, 3), noise(g / R * [1, 3.5, 1] + seed, 3, 2); crack = np.abs(noise(g / R + 9 + seed, 2.0, 2) - .5) * 2; V.d = (V.d + R * (.30 * (n1 - .5) + .10 * (n2 - .5) + .10 * (n3 - .5) + .055 * sstep(.10, .0, crack)).reshape(V.n)).astype(np.float32); return props.whole(V)

def cliff(seed, L=150., H=44., D=46., vox=1.05):
    """A headland for the ends of the bay: bedded rock with gullies, ledges and a scree foot, turf on top."""
    V = Volume((-L / 2 - 14, -9, -D / 2 - 12), (L / 2 + 14, H * 1.25, D / 2 + 12), vox); x, y, z = np.meshgrid(*[V.lo[i] + V.vox * np.arange(V.n[i]) for i in range(3)], indexing='ij'); g = np.stack([x, y, z], -1).reshape(-1, 3); N = lambda f, o, s=(1, 1, 1), k=0: noise(g * s + seed * 13 + k, f, o).reshape(V.n) - .5; t = x / (L / 2); top = H * (1 - .55 * np.abs(t) ** 2.4) * (1 + .35 * N(.018, 2, (1, 0, 1))); face = D / 2 * (1 - .55 * np.abs(t) ** 3) + 13 * N(.022, 3, (1, .25, 1)) + 5 * N(.075, 3, (1, .12, 1)); step = y / 6.5 + .8 * N(.03, 2) + .05 * x; ledge = (np.abs((step % 1) - .5) * 2 - .5) * 1.6; d = np.maximum(np.abs(z) - face - (H - y) * .16 - ledge, y - top); d = np.maximum(d, np.abs(x) - L / 2 - 8 * N(.05, 2)) + 2.6 * N(.16, 3) + 1.2 * sstep(.06, 0, np.abs(N(.05, 2, (1, .3, 1), 7))); scree = y + 9 - .62 * (D / 2 + 16 - np.abs(z)) * (1 - np.abs(t) ** 4) + 5 * N(.1, 3); V.d = np.minimum(d, scree * .8).astype(np.float32) * .7; return props.whole(V)

def rock_mesh(V, tris, seed, scale=4., weed=1.1, turf_top=0.):
    M = props.stone_mesh(V, tris, seed); p, n, uv, j, w, f = M.arrays(); N = noise(p + seed, .7 if turf_top == 0 else .06, 4); shade = M.color.max(1, keepdims=True); c = np.ones((len(p), 3)) * mix(.75, 1.05, N)[:, None] * sat(shade * 1.15); wet = sstep(weed + 1.2, weed, p[:, 1] + 1.2 * (N - .5)); green = sstep(weed, weed * .4, p[:, 1] + 1.4 * (N - .5)) * sstep(.40, .52, noise(p + 5, 1.6, 3)); c = c * mix(1, .62, wet)[:, None]; c = mix(c, A(.20, .235, .075) * mix(.6, 1.2, N)[:, None], (.85 * green)[:, None])
    if turf_top: g = sstep(.55, .80, n[:, 1] + .5 * (N - .5)) * sstep(9, 16, p[:, 1]); c = mix(c, A(.42, .48, .15) * mix(.55, 1.15, N)[:, None], g[:, None])
    M.color = c; M.uv = [u * 4. / scale for u in M.uv]; return M

def driftwood(seed, L, R):
    r = np.random.default_rng(seed); M = Mesh(); cols = []
    def limb(a, d, L, R, dep):
        n = 12; b = nrm(np.cross(d, r.normal(size=3))); t = np.linspace(0, 1, n); P = a + d * (L * t)[:, None] + b * (L * r.uniform(.04, .14) * np.sin(t * np.pi * r.uniform(.8, 1.6)))[:, None] + r.normal(0, .004 * L, (n, 3)); P[:, 1] = np.maximum(P[:, 1], R * .25); rad = R * (1 - .78 * t ** 1.4) * (1 + .12 * np.sin(t * 23 + seed)); p, no, u, f, _ = tube(P, rad, 14 if dep == 0 else 9, (0, 0, .5, L / 3)); p = p + no * (R * .30 * (noise(p * [6, 6, 6] + seed, 1, 3) - .5))[:, None]; M.add(p, smooth_normals(p, f), u, f, 0); cols.append(np.ones((len(p), 3)) * mix(.75, 1.2, noise(p, 3, 2))[:, None] * mix(.5, 1, sstep(0, R * 1.5, p[:, 1]))[:, None])
        if dep < 2: [limb(P[k], nrm(d * r.uniform(.3, .9) + r.normal(size=3) * [1, .6, 1] * .8), L * r.uniform(.22, .45), rad[k] * .6, dep + 1) for k in r.choice(np.arange(3, n - 1), 3 if dep == 0 else 1, replace=False)]
    limb(A(-L / 2, R * .6, 0), nrm(A(1, .02, .08)), L, R, 0)
    for k in range(7): a = k / 7 * 2 * np.pi; limb(A(-L / 2 + .06, R * .7, 0), nrm(A(-.55, math.sin(a) * .9, math.cos(a))), R * r.uniform(2.2, 4.0), R * .30, 2)
    M.color = np.concatenate(cols); return M

def stakes(seed, L=6.):
    """A length of sharpened stakes, braced and leaning towards the enemy (+z)."""
    r = np.random.default_rng(seed); M = Mesh(); cols = []
    def pole(a, b, R, tip=True): t = np.linspace(0, 1, 7); P = A(*a) + (A(*b) - A(*a)) * t[:, None] + r.normal(0, .006, (7, 3)); rad = np.full(7, R) * r.uniform(.92, 1.06, 7); P = np.r_[P[:-1], P[-1:] - nrm(P[-1:] - P[:1]) * R * 5, P[-1:]] if tip else P; rad = np.r_[rad, .004] if tip else rad; p, n, u, f, _ = tube(P, rad, 10, (0, 0, .4, 1)); M.add(p, n, u, f, 0); cols.append(np.ones((len(p), 3)) * r.uniform(.6, .95) * mix(.45, 1, sstep(-.1, .5, p[:, 1]))[:, None])
    for x in np.arange(-L / 2, L / 2, .42): x = x + r.normal(0, .05); h = r.uniform(1.25, 1.6); pole((x, -.5, -.55), (x + r.normal(0, .08), h, .75 + r.normal(0, .08)), r.uniform(.042, .060))
    pole((-L / 2 - .2, .55, .02), (L / 2 + .1, .60, .02), .045, False); [pole((x, -.4, .75), (x, .75, -.05), .045, False) for x in np.linspace(-L / 2 + .4, L / 2 - .6, 4)]; M.color = np.concatenate(cols); return M

def boat():
    """A flat-bottomed marsh punt, hauled out and left on its side of the tide line."""
    M = Mesh(); cols = []; r = np.random.default_rng(2)
    def bd(pts, ups, w, t): p, n, u, f = props.plank(pts, ups, w, t, r.random()); M.add(p, n, u, f, 0); cols.append(np.ones((len(p), 3)) * r.uniform(.55, .85) * mix(A(.75, .85, .5), A(1, 1, 1), sstep(0, .5, p[:, 1])[:, None]))
    zs = np.linspace(-2.6, 2.6, 13); hw = lambda z: .62 * (1 - abs(z / 2.75) ** 3.2) + .10; ke = lambda z: .06 + .34 * abs(z / 2.6) ** 3
    for i in range(5): q = (i - 2) / 2.5; bd([(hw(z) * q * .82, ke(z), z) for z in zs], [(1, 0, 0)] * 13, .125, .016)
    for s in (1, -1):
        for k in range(3): bd([(s * (hw(z) * (.86 + .10 * k)), ke(z) + .09 + .155 * k, z) for z in zs], [nrm(A(s * .28, 1, 0))] * 13, .088, .014)
        bd([(s * (hw(z) * 1.12), ke(z) + .50, z) for z in zs], [(1, 0, 0)] * 13, .045, .02)
    for z in (-1.5, -.2, 1.2): bd([(-hw(z) * 1.05, ke(z) + .36, z), (hw(z) * 1.05, ke(z) + .36, z)], [(0, 0, 1)] * 2, .13, .018)
    for z in (-2.62, 2.62): bd([(-hw(z) * 1.1, ke(z) + .22, z), (hw(z) * 1.1, ke(z) + .22, z)], [(0, 1, 0)] * 2, .28, .03)
    bd([(.95, .03, -1.6), (1.15, .05, 1.5)], [(1, 0, 0)] * 2, .03, .022); bd([(1.15, .05, 1.5), (1.21, .05, 2.2)], [(1, 0, 0)] * 2, .085, .010); c, s = math.cos(.13), math.sin(.13); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]); M.p = [p @ R.T - A(0, .03, 0) for p in M.p]; M.n = [n @ R.T for n in M.n]; M.color = np.concatenate(cols); return M


# ------------------------------------------------------------------ the field itself: must match RawHeight in StrandSim.cpp
def hsh(i, j): i, j = i.astype(np.int64), j.astype(np.int64); h = ((i & 0xffffffff) * 374761393 + (j & 0xffffffff) * 668265263) & 0xffffffff; s = np.where(h >= 2 ** 31, h - 2 ** 32, h); h = ((h ^ ((s >> 13) & 0xffffffff)) * 1274126177) & 0xffffffff; s = np.where(h >= 2 ** 31, h - 2 ** 32, h); return (h ^ ((s >> 16) & 0xffffffff)) / 4294967296.
def vn(x, z): i, j = np.floor(x), np.floor(z); a, b = x - i, z - j; a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b); return (hsh(i, j) * (1 - a) + hsh(i + 1, j) * a) * (1 - b) + (hsh(i, j + 1) * (1 - a) + hsh(i + 1, j + 1) * a) * b
def fbm(x, z, o):
    s, a = 0, .5
    for _ in range(o): s = s + a * vn(x, z); x, z, a = x * 2.03 + 17.1, z * 2.03 + 9.7, a * .5
    return s
def smooth(a, b, v): t = sat((v - a) / (b - a)); return t * t * (3 - 2 * t)
def height(x, z):
    h = 2.2 - z * .0075 + (fbm(x * .012, z * .012, 3) - .44) * 1.1
    for cx, w, ph in ((-175, 38, .4), (190, 46, 2.1), (-560, 60, 1.2), (610, 52, 3.3)): d = np.abs(x - cx - np.sin(z * .011 + ph) * w - np.sin(z * .031) * 9); h = h - (1 - smooth(4, 20, d)) * smooth(-260, 60, z)
    h = h + 6.5 * (1 - smooth(8, 85, np.hypot(x + 55, z + 230))); h = h + smooth(-400, -560, z) * (5 + 26 * fbm(x * .0065 + 3, z * .009, 4) ** 1.5); h = h + smooth(880, 1180, np.abs(x)) * (6 + 46 * fbm(x * .006, z * .006 + 40, 4)) * smooth(520, 200, z); return h - smooth(540, 780, z) * 9

def field(out):
    x, z = np.meshgrid(np.arange(2400) - 1199.5, np.arange(1600) - 799.5); h = height(x, z); gz, gx = np.gradient(h); steep = np.hypot(gx, gz); n1, n2, n3 = fbm(x * .03 + 5, z * .03, 4), fbm(x * .011 + 60, z * .011, 4), fbm(x * .12, z * .12, 3); grass = sstep(6.4, 9.2, h + (n1 - .47) * 5) ; tide_line = np.exp(-((h - 1.9 - (n1 - .47) * 1.4) / .55) ** 2); sh = sat(tide_line * sstep(.46, .56, n2) + sstep(.30, .50, steep)) * (1 - grass); lane = np.exp(-(np.abs(x) / 330) ** 4) * np.exp(-(np.abs(z + 10) / 330) ** 4); tr = lane * sstep(.36, .56, n2 * .6 + n3 * .4) * (1 - grass); low = gaussian_filter(h, 14) - h; pool = sstep(.04, .28, low + (n1 - .47) * .5) * sstep(3.4, 2.2, h) * (1 - grass); m = to8(np.stack([grass, sh, tr, pool], -1)); Image.fromarray(m, 'RGBA').save(os.path.join(out, 'Textures', 'T_StrandField.png'))
    r = np.random.default_rng(20); at = lambda X, Z: float(height(np.array([X]), np.array([Z]))[0]); S = {}
    def put(name, n, test, s0=.8, s1=1.2, sink=0., tilt=0.):
        L = S.setdefault(name, []); tries = 0
        while len(L) < n and tries < n * 400:
            tries += 1; X, Z = r.uniform(-1190, 1190), r.uniform(-790, 790); i, j = int(X + 1199.5), int(Z + 799.5)
            if r.random() < test(X, Z, i, j): L.append([round(X, 2), round(at(X, Z) - sink, 2), round(Z, 2), round(r.uniform(0, 6.283), 3), round(r.uniform(s0, s1), 2)])
    clear = lambda X, Z: abs(X) > 14 or Z < -470 or Z > 640      # nothing under the bridge
    put('marram_a', 5200, lambda X, Z, i, j: grass[j, i] * sstep(.42, .58, n3[j, i]) + .30 * sstep(5, 7, h[j, i]) * (1 - grass[j, i]), .7, 1.35, .03); put('marram_b', 3000, lambda X, Z, i, j: grass[j, i] * sstep(.45, .6, n1[j, i]), .7, 1.3, .03); put('samphire', 2600, lambda X, Z, i, j: (1.7 < h[j, i] < 5.2) * sstep(.52, .62, n1[j, i]) * (1 - lane[j, i]) * clear(X, Z), .7, 1.3, .01); put('wrack', 1500, lambda X, Z, i, j: tide_line[j, i] ** 2 * clear(X, Z) * (1 - .6 * lane[j, i]), .7, 1.6, .01)
    put('boulder_a', 70, lambda X, Z, i, j: (sh[j, i] * .4 + (abs(X) > 860) * .7) * (abs(X) > 420) * (-1.5 < h[j, i] < 14), .6, 1.6, .35); put('boulder_b', 120, lambda X, Z, i, j: (sh[j, i] * .5 + (abs(X) > 860) * .5) * (abs(X) > 380) * (-1.5 < h[j, i] < 14), .6, 1.7, .2); put('boulder_c', 260, lambda X, Z, i, j: (sh[j, i] * .7 + (abs(X) > 800) * .3) * (abs(X) > 330) * (-1.5 < h[j, i] < 12), .5, 1.6, .06); put('driftwood_a', 34, lambda X, Z, i, j: tide_line[j, i] * (abs(X) > 60) * (1 - .7 * lane[j, i]), .8, 1.3, .06); put('driftwood_b', 60, lambda X, Z, i, j: tide_line[j, i] * (abs(X) > 40) * (1 - .6 * lane[j, i]), .7, 1.4, .03)
    S['boat_punt'] = [[X, round(at(X, Z), 2), Z, a, 1.] for X, Z, a in ((-118, -310, .7), (-131, -304, 1.1), (246, -322, -.5), (-402, -215, 2.2))]; S['stakes'] = [[float(X), round(at(X, Z0), 2), Z0, a, 1.] for a, Z0, xs in ((0., -262., [q for q in range(-260, 261, 8) if abs(q) > 18 and (q // 8) % 6]),) for X in xs]
    S['headland'] = [[-1330, round(at(-1190, 120) - 6, 2), 60, 1.32, 1.5], [-1390, -8, 420, 1.75, 1.15], [1340, round(at(1190, 80) - 6, 2), 40, -1.30, 1.45], [1420, -8, 390, -1.8, 1.05], [-1750, -9, 780, 1.2, 1.8], [1880, -9, 860, -1.1, 1.9]]; S['sea_stack'] = [[-1010, -7.5, 690, .4, 1.], [-930, -8.2, 760, 2.1, .62], [1060, -8, 735, 1.3, .85]]
    json.dump(dict(note='x, y, z in metres (y up), heading in radians, scale. Heights come from RawHeight; sample HeightAt again if the ground changes.', field=dict(file='Textures/T_StrandField.png', metres=[2400, 1600], origin='first pixel is x = -1200, z = -800', R='turf', G='shingle', B='trodden mud', A='standing water'), pieces=S), open(os.path.join(out, 'scatter.json'), 'w'), separators=(',', ':')); print({k: len(v) for k, v in S.items()}, flush=True)

def make_props(out):
    info = []; mats = {k: [dict(name=k, double=k == 'foliage', mask=k == 'foliage')] for k in ('cliffrock', 'timber', 'foliage')}
    def put(name, mk, mat, lods): ms = [(f'lod{i}', mk(t), 0) for i, t in enumerate(lods)]; write_glb(os.path.join(out, name + '.glb'), ms, materials=mats[mat]); info.append(dict(file=name + '.glb', material=mat, triangles={n: m.tris() for n, m, _ in ms})); print(name, info[-1]['triangles'], flush=True)
    for n, sd, R, vx, l in (('boulder_a', 3, 2.2, .062, (30000, 4000, 600)), ('boulder_b', 11, 1.1, .033, (16000, 2000, 300)), ('boulder_c', 23, .42, .0135, (6000, 700, 120))): V = boulder(sd, R, vx); put(n, lambda t, V=V: rock_mesh(V, t, sd, 3., R * .15), 'cliffrock', l)
    V = cliff(2); put('headland', lambda t: rock_mesh(V, t, 2, 11., 3.5, 1.), 'cliffrock', (160000, 24000, 4000)); W = cliff(5, 34., 52., 27., .62); put('sea_stack', lambda t: rock_mesh(W, t, 5, 9., 3.5, 1.), 'cliffrock', (90000, 14000, 2500))
    put('driftwood_a', lambda t: driftwood(4, 5.2, .27), 'timber', (0,)); put('driftwood_b', lambda t: driftwood(9, 2.6, .12), 'timber', (0,)); put('stakes', lambda t: stakes(3), 'timber', (0,)); put('boat_punt', lambda t: boat(), 'timber', (0,))
    put('marram_a', lambda t: join(cards('marram', 9 * t // 3, 1.05, 1), cards('marram_dry', t, .9, 2)), 'foliage', (3, 1)); put('marram_b', lambda t: join(cards('marram_dry', 7 * t // 3, .95, 5), cards('marram', t, .7, 6)), 'foliage', (3, 1)); put('samphire', lambda t: cards('samphire', t, .32, 7), 'foliage', (7, 3)); put('wrack', lambda t: join(cards('weed', t, .85, 8, True), cards('weed', max(1, t // 2), .5, 9, True)), 'foliage', (6, 2)); json.dump(info, open(os.path.join(out, 'landscape.json'), 'w'), indent=1)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out + '/Textures', exist_ok=True); a = sys.argv[2:]; G = dict(tidal=tidal, dry=dry, trodden=trodden, shingle=shingle, turf=turf, rock=rock, foliage=foliage)
    [G[k](out) for k in G if k in a or 'ground' in a or not a]
    if 'props' in a or not a: make_props(out)
    if 'field' in a or not a: field(out)
