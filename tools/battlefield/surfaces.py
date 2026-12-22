"""Makes the strand's ground surfaces from nothing: rippled sand, trampled mud, shingle, salt turf, sea rock and timber, and the water.

  python surfaces.py <out dir> [name ...]          needs numpy, scipy and pillow; about 10 seconds each

Every surface is a height field that tiles, built feature by feature, with colour and roughness following from it.
Writes T_Ground_<Name>_BaseColor.jpg, _Normal.jpg (DirectX) and _ORH.jpg: occlusion, roughness, height (for blending).
"""
import os, sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

N = 2048
A = lambda *v: np.array(v, np.float32)
sat = lambda x: np.clip(x, 0, 1)
def step(a, b, x): t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * (t[..., None] if np.ndim(a) and np.shape(a)[-1:] == (3,) and np.ndim(t) == 2 else t)
def blur(h, s): return gaussian_filter(h, s, mode='wrap')

class Tile:
    def __init__(s, size, seed): s.size, s.r, s.px = size, np.random.default_rng(seed), size / N; f = np.fft.fftfreq(N, s.px).astype(np.float32); s.fx, s.fy = np.meshgrid(f, f[:, None].ravel()); s.f = np.hypot(s.fx, s.fy)
    def shape(s, gain):
        """Noise with a chosen spectrum: gain(cycles per metre, fx, fy). Zero mean, unit spread, and it tiles."""
        g = gain(np.maximum(s.f, 1e-6)); g[0, 0] = 0; h = np.fft.ifft2(np.fft.fft2(s.r.standard_normal((N, N)).astype(np.float32)) * g).real.astype(np.float32); return h / h.std()
    def noise(s, big, beta=2.0): lo = 1 / big; return s.shape(lambda f: f ** (-beta) * (f > lo * .5) * np.exp(-(f * s.px * 2.2) ** 4))      # big: the largest feature, in metres
    def ripples(s, wave, spread, turn): return s.shape(lambda f: np.exp(-((f - 1 / wave) * wave / .2) ** 2) * np.exp(-(np.sin(np.arctan2(s.fy, s.fx) - turn) / spread) ** 2))
    def stamp(s, x, y, reach):
        """Wrapped pixel indices and offsets in metres of a square patch round a point."""
        c, d, k = int(x / s.px), int(y / s.px), int(reach / s.px) + 2; i = np.arange(-k, k + 1); return np.ix_((d + i) % N, (c + i) % N), (i * s.px)[None, :].astype(np.float32), (i * s.px)[:, None].astype(np.float32)

def pebbles(t, H, C, R, count, small, big, tones, sink=.35, where=None):
    """Rounded stones, largest first, each lying on what is already there."""
    r = t.r; sizes = np.sort(small * (big / small) ** (r.random(count) ** 1.9))[::-1]
    for q in sizes:
        x, y = r.random(2) * t.size
        if where is not None and where[int(y / t.px) % N, int(x / t.px) % N] < r.random(): continue
        at, dx, dy = t.stamp(x, y, q * 1.35); a = r.random() * 6.28; u, v = dx * np.cos(a) + dy * np.sin(a), dy * np.cos(a) - dx * np.sin(a); e = r.uniform(.62, .95); ang = np.arctan2(v, u); d = (np.abs(u / q) ** 2.4 + np.abs(v / (q * e)) ** 2.4) ** (1 / 2.4) * (1 + .07 * np.sin(ang * 2 + a * 5) + .05 * np.sin(ang * 3 + a * 9)); inside = d < 1
        base = np.median(H[at][inside]) if inside.any() else 0; top = base + q * r.uniform(.45, .75) * (np.sqrt(np.maximum(0, 1 - d ** 2.2)) - sink) + u * r.normal(0, .12) + v * r.normal(0, .12); m = inside & (top > H[at]); tone = tones[r.integers(len(tones))] * r.uniform(.6, 1.35); vein = 1 + .35 * np.exp(-((u * np.cos(a * 3) + v * np.sin(a * 3) - q * .2) / (q * .07)) ** 2) * (r.random() < .22)
        H[at] = np.where(m, top, H[at]); C[at] = np.where(m[..., None], tone * vein[..., None], C[at]); R[at] = np.where(m, r.uniform(.45, .7), R[at])

def strands(t, H, C, R, count, length, width, tones, lift, rough=.8, bend=.6, where=None, lean=None):
    """Blades, straw or weed: thin curved strips laid over one another."""
    r = t.r
    for k in range(count):
        x, y = r.random(2) * t.size
        if where is not None and where[int(y / t.px) % N, int(x / t.px) % N] < r.random(): continue
        L, w, a, b = length * r.uniform(.5, 1.3), width * r.uniform(.6, 1.3), (r.random() * 6.28 if lean is None else r.normal(*lean)), r.normal(0, bend); n = max(6, int(L / t.px / 1.1)); s = np.linspace(0, 1, n); g = a + b * s; px, py = x + np.cumsum(np.cos(g)) * L / n, y + np.cumsum(np.sin(g)) * L / n; half = max(1, int(np.ceil(w / t.px / 2))); o = np.arange(-half, half + 1); W = w * .5 * np.minimum(1, (1 - s) * 2.2 + .12)
        off = o[None, :] * t.px; X, Y = px[:, None] - np.sin(g)[:, None] * off, py[:, None] + np.cos(g)[:, None] * off; m = np.abs(off) <= np.maximum(W[:, None], t.px * .5); i, j = ((Y / t.px).astype(int) % N)[m], ((X / t.px).astype(int) % N)[m]
        z = lift * r.uniform(.3, 1) * (np.sin(s * 2.4 + .3) * .8 + .2)[:, None] + (1 - (off / np.maximum(W[:, None], t.px)) ** 2) * w * .3; z = np.broadcast_to(z, m.shape)[m] + base_at(H, i, j, k); up = z > H[i, j]; i, j = i[up], j[up]; H[i, j] = z[up]; tone = tones[r.integers(len(tones))] * r.uniform(.6, 1.3); shade = np.broadcast_to((.55 + .6 * s)[:, None], m.shape)[m][up]; C[i, j] = tone * shade[:, None]; R[i, j] = rough
LOW = {}
def base_at(H, i, j, k):
    if k % 4000 == 0: LOW['h'] = blur(H, 12)
    return LOW['h'][i, j]

def boot(t, H, x, y, turn, left, deep, K):
    """One footprint: a hobnailed sole and heel pressed in, with the mud squeezed up round it."""
    r = t.r; at, dx, dy = t.stamp(x, y, .3); u, v = dx * np.cos(turn) + dy * np.sin(turn), (dy * np.cos(turn) - dx * np.sin(turn)) * (1 if left else -1); w = t.warp[at] * .011; u, v = u + w, v + t.warp2[at] * .009
    sole = np.hypot((u - .055) / .098, (v - .006) / .05); heel = np.hypot((u + .092) / .042, v / .036); waist = np.maximum(np.abs(u + .025) / .075, np.abs(v + .004) / .032); d = np.minimum(np.minimum(sole, heel), waist * 1.02); press = 1 - step(.84, 1.06, d); rim = np.exp(-((d - 1.24) / .2) ** 2) * (.6 + .4 * np.sin(np.arctan2(v, u) * 3 + x * 9)); floor = np.median(H[at][press > .9]) - deep if (press > .9).any() else 0
    floor = floor + u * r.normal(-.05, .06) + t.fine[at] * .0005 - .004 * step(.35, .1, np.minimum(np.abs(((u + .5) % .03) - .015), 1) / .03 + np.abs(((v + .5) % .027) - .0135) / .027) * (r.random() < .55); H[at] = H[at] * (1 - press) + np.minimum(H[at], floor) * press + rim * deep * .42; K[at] = np.maximum(K[at] * .9, press)

def mud(name='Mud'):
    t = Tile(3.0, 5); r = t.r; t.warp, t.warp2, t.fine = t.noise(.11, 3.2), t.noise(.11, 3.2), t.noise(.03, 1.5)
    H = t.noise(1.6, 2.4) * .012 + np.abs(t.noise(.35, 1.9)) * -.008; K = np.zeros((N, N), np.float32)
    for k in range(210): boot(t, H, *(r.random(2) * t.size), (0 if r.random() < .5 else np.pi) + r.normal(0, .6), k % 2, r.uniform(.014, .036), K)
    slip = t.shape(lambda f: np.exp(-((f - 40) / 25) ** 2) * np.exp(-(t.fy * .05) ** 2)); H += slip * .0006 * step(.2, 1.2, t.noise(.7, 2)) + t.noise(.06, 2.2) * .0013 + t.fine * .00022
    lumps = t.noise(.05, 2.6); H += np.maximum(0, lumps - 1.0) * .0075 * step(-.3, .8, t.noise(.5, 2))      # kicked-up clods
    low = blur(H, 40); deep = blur(H, 5) - low; level = np.percentile(H, 13); pool = step(.0015, -.0015, H - level - (low - low.mean()) * .4); dry = step(-.012, .022, H - low * .6) * step(-.8, .9, t.noise(.8, 2))
    C = mix(np.broadcast_to(A(.052, .039, .028), (N, N, 3)), A(.135, .104, .073), dry); C = C * (1 + .13 * t.noise(.25, 1.5) + .04 * t.fine)[..., None] * (1 + sat(-deep * 18) * -.35)[..., None]; R = mix(.3, .74, dry) + .03 * t.fine
    pebbles(t, H, C, R, 420, .003, .016, [A(.16, .14, .12), A(.1, .09, .08), A(.24, .2, .15)], .5); strands(t, H, C, R, 520, .09, .0032, [A(.36, .27, .12), A(.25, .18, .08), A(.13, .1, .05)], .004, .75)
    m = pool > 0; H = np.where(m, H * (1 - pool) + level * pool + (low - low.mean()) * .4 * pool, H); C = mix(C, C * .55 + A(.012, .011, .009), pool); R = R * (1 - pool) + .05 * pool; return t, H, C, R

def sand():
    t = Tile(3.0, 8); r = t.r; f = t.ripples(.085, .34, np.pi / 2) + .35 * t.ripples(.13, .5, np.pi / 2 + .5); amp = .4 + .6 * step(-1.2, .6, t.noise(1.4, 2)); lean = np.roll(f, 5, 0); crest = np.tanh(f * .9) * .5 + np.tanh(lean * 1.4) * .5; H = np.sign(crest) * np.abs(crest) ** 1.25 * .0062 * amp + t.noise(1.5, 2.3) * .006; grain = t.noise(.004, .3); H += t.noise(.05, 1.6) * .0007 + grain * .00028
    for _ in range(46):      # lugworm casts and their dimples
        x, y = r.random(2) * t.size; at, dx, dy = t.stamp(x, y, .05); d = np.hypot(dx, dy); q = r.uniform(.009, .018); coil = np.sin(d * 900 + np.arctan2(dy, dx) * 1.0) * .5 + .5; H[at] += np.exp(-(d / q) ** 2) * (.009 + .005 * coil) - .007 * np.exp(-(np.hypot(dx - .045, dy + .01) / .011) ** 2)
    low = blur(H, 14); rel = (H - low) / .006; damp = step(.5, -.9, rel + .4 * t.noise(.6, 2)); C = mix(np.broadcast_to(A(.33, .262, .178), (N, N, 3)), A(.15, .119, .084), damp * .85); C = C * (1 + .055 * grain + .07 * t.noise(.5, 1.7))[..., None]; dark = step(.2, 1.3, t.ripples(.085, .5, np.pi / 2) * .3 - rel * .5 + .5 * t.noise(.3, 1.5)); C = mix(C, C * A(.55, .53, .55), dark * .55); R = mix(.88, .42, damp)      # heavy dark grains gather in the troughs
    trough = step(.1, -.6, rel); pebbles(t, H, C, R, 900, .0018, .009, [A(.45, .4, .32), A(.2, .18, .17), A(.5, .47, .42), A(.12, .1, .1)], .45, trough); strands(t, H, C, R, 90, .07, .004, [A(.05, .045, .02), A(.09, .07, .03)], .003, .5); return t, H, C, R

def shingle():
    t = Tile(2.5, 12); H = t.noise(1.2, 2.2) * .012; C = np.broadcast_to(A(.12, .1, .078), (N, N, 3)).copy() * (1 + .15 * t.noise(.02, 1))[..., None]; R = np.full((N, N), .8, np.float32); tones = [A(.2, .195, .19), A(.13, .135, .145), A(.26, .23, .19), A(.3, .285, .26), A(.17, .13, .1), A(.09, .092, .1), A(.24, .17, .13)]
    pebbles(t, H, C, R, 7600, .008, .062, tones, .2); pebbles(t, H, C, R, 5200, .004, .012, tones, .3, step(.004, -.012, H - blur(H, 25))); g = t.noise(.01, .8); C *= (1 + .1 * g + .1 * t.noise(.05, 1.2))[..., None]; H += g * .0004; silt = step(-.004, -.026, H - blur(H, 20)); C = mix(C, A(.115, .093, .068), silt * .8); R = mix(R, .7, silt); weed = step(1.1, 1.8, t.noise(.5, 1.8)); C = mix(C, C * A(.62, .68, .38), weed * .6); return t, H, C, R

def turf():
    t = Tile(2.5, 21); H = t.noise(.5, 2) * .016; C = np.broadcast_to(A(.06, .046, .03), (N, N, 3)).copy(); R = np.full((N, N), .9, np.float32); bare = step(1.5, .7, t.noise(.6, 1.9)); live = [A(.115, .135, .04), A(.15, .15, .055), A(.08, .105, .035), A(.2, .175, .08)]; dead = [A(.3, .235, .125), A(.23, .17, .09), A(.36, .3, .18)]
    strands(t, H, C, R, 9000, .1, .0035, dead, .006, .85, 1.2, bare); strands(t, H, C, R, 26000, .11, .0036, live + dead[:1], .024, .7, .7, bare, (.5, .9)); strands(t, H, C, R, 5000, .07, .003, live[1:] + dead, .034, .7, .6, bare); return t, H, C * (1 + .16 * t.noise(.7, 1.8))[..., None], R

def rock():
    t = Tile(4.0, 33); y, x = np.mgrid[0:N, 0:N].astype(np.float32) * t.px; wx, wy = t.noise(1.4, 2.1) * .09, t.noise(1.4, 2.1) * .09; bed = (y + wy) * 5 / t.size * 2 * 3; k = np.floor(bed); fr = bed - k; tilt = np.sin(k * 12.99 % 30 * 2.1) ; H = (tilt * .03 + (fr ** 1.6) * .045 * (1 + .4 * tilt)).astype(np.float32); H = H * step(-1.6, .2, t.noise(1, 1.9)) + t.noise(1.3, 2.2) * .02
    crack = lambda n, w: np.exp(-(np.abs(n) / w) ** 1.2); cr = crack(t.noise(.9, 2.2), .02) + .7 * crack(t.noise(.5, 2.1), .025) * step(0, .8, t.noise(1, 2)); H -= sat(cr) * .022; H += t.noise(.12, 1.6) * .003 + np.abs(t.noise(.03, 1.2)) * -.0011; pits = t.noise(.03, 1.0); H -= np.maximum(0, pits - 1.3) * .0035
    cav = sat((blur(H, 9) - H) / .008); C = mix(np.broadcast_to(A(.17, .158, .142), (N, N, 3)), A(.085, .08, .076), step(-.8, 1.1, t.noise(.9, 1.7) + tilt * .4)); C = mix(C, A(.2, .15, .095), step(.7, 1.7, t.noise(.5, 1.7)) * .6) * (1 + .12 * t.noise(.04, .9))[..., None]; C = mix(C, C * .45, cav); lich = step(1.2, 1.45, t.noise(.16, 1.3)) * (1 - cav); C = mix(C, A(.33, .33, .27), lich * .6); C = mix(C, A(.36, .24, .06), step(1.9, 2.1, t.noise(.1, 1.2)) * .7); R = .82 - .12 * cav + .04 * t.noise(.05, 1); return t, H, C, R

def stone():
    """Dressed stone that has stood in the weather: no bedding lines, so that it suits a cut block or a cobble whichever way it lies."""
    t = Tile(2.0, 61); slow, mid, fine = t.noise(.45, 1.9), t.noise(.12, 1.5), t.noise(.022, 1.0); peck = t.noise(.05, .9); H = slow * .003 + mid * .0016 + fine * .0005; scar = step(.9, 1.5, t.noise(.22, 1.6)); H -= scar * .0045
    pits = step(1.25, 1.9, peck); H -= pits * .0032; crack = np.exp(-(np.abs(t.noise(.6, 2.2)) / .006) ** 1.2) * step(.6, 1.4, t.noise(.7, 2)); H -= crack * .006; cav = sat((blur(H, 7) - H) / .0035)
    C = mix(np.broadcast_to(A(.235, .225, .208), (N, N, 3)), A(.135, .133, .13), step(-1., 1.2, slow * .7 + mid * .5)); C = mix(C, A(.29, .272, .24), scar * .55); C = mix(C, A(.215, .165, .105), step(.9, 1.9, t.noise(.3, 1.7)) * .5) * (1 + .13 * fine)[..., None]
    grain = t.noise(.006, .3); C = mix(C, A(.06, .06, .062), step(1.5, 2.2, grain) * .6); C = mix(C, A(.42, .41, .38), step(1.6, 2.3, -grain) * .45); C = mix(C, C * .42, sat(cav + crack))
    lich = step(1.15, 1.4, t.noise(.11, 1.3) + .15 * fine) * (1 - cav); C = mix(C, A(.36, .37, .32), lich * .55); C = mix(C, A(.34, .21, .045), step(2.0, 2.2, t.noise(.07, 1.2) + .1 * fine) * .7)
    return t, H, C, .84 - .1 * cav + .04 * fine

def wood():
    """Grey sea-worn timber, the grain running along x: ridged where the soft wood has gone, split along the grain."""
    t = Tile(2.0, 44); a = t.shape(lambda f: np.exp(-((np.abs(t.fy) - 70) / 60) ** 2) * np.exp(-(t.fx / 1.6) ** 2)); b = t.shape(lambda f: np.exp(-((np.abs(t.fy) - 260) / 160) ** 2) * np.exp(-(t.fx / 6) ** 2)); slow = t.noise(.5, 2); H = np.tanh(a * .9) * .0012 + b * .00035 + slow * .001
    split = np.exp(-(np.abs(t.shape(lambda f: np.exp(-(t.fy / 14) ** 2) * np.exp(-(t.fx / .8) ** 2))) / .018) ** 1.5) * step(-.2, .9, t.noise(.7, 1.8)); H -= split * .006
    C = mix(np.broadcast_to(A(.2, .178, .15), (N, N, 3)), A(.1, .078, .056), step(-.9, 1.1, a + b * .5)) * (1 + .1 * b + .12 * slow)[..., None]; C = mix(C, A(.085, .1, .045), step(.8, 1.9, t.noise(.4, 1.8)) * .5); C = mix(C, C * .2, split)
    for _ in range(16):      # knots
        x, y = t.r.random(2) * t.size; at, dx, dy = t.stamp(x, y, .06); d = np.hypot(dx * .6, dy) / t.r.uniform(.008, .017); k = np.exp(-d ** 2); C[at] = mix(C[at], A(.055, .036, .022), k * .9); H[at] += k * .0015 * np.sin(d * 9)
    return t, H, C, .84 - .06 * step(0, 1, a)

def water(out):
    """The sea's own surface: small wind waves as a normal map, and a sheet of torn foam."""
    t = Tile(6.0, 70); wave = lambda k0, wide, turn: t.shape(lambda f: np.exp(-(np.log(f / k0) / wide) ** 2) * (.25 + np.maximum(0, np.cos(np.arctan2(t.fy, t.fx) - turn)) ** 3 + np.maximum(0, -np.cos(np.arctan2(t.fy, t.fx) - turn)) ** 3)); H = wave(1.1, .55, 1.4) * .022 + wave(3.2, .5, 1.1) * .0065 + wave(9, .5, 1.7) * .0018; H = H + np.maximum(0, H) ** 2 * 6; gx, gy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * t.px), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * t.px); n = np.dstack([-gx, -gy, np.ones_like(H)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    cell = np.minimum(np.abs(t.noise(.6, 2.7)), np.abs(t.noise(.4, 2.6)) * 1.2); lace = np.exp(-(cell / .13) ** 1.2); foam = sat(lace * .9 + step(.9, 2, t.noise(.9, 2.4)) * .6 - .25 * step(.5, 1.5, t.noise(.03, 1))); put = lambda a, name: Image.fromarray((sat(a) * 255 + .5).astype(np.uint8)).save(os.path.join(out, name), quality=90, subsampling=0); put(n * .5 + .5, 'T_Field_Water_Normal.jpg'); put(np.dstack([foam, sat(H / .14 + .5), lace]), 'T_Field_Foam.jpg')

def save(out, name, t, H, C, R):
    H = H.astype(np.float32); gx, gy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * t.px), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * t.px); n = np.dstack([-gx, -gy, np.ones_like(H)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    ao = np.ones_like(H)
    for s, k in ((3, .28), (9, .3), (28, .32)): ao -= k * sat((blur(H, s) - H) / (s * t.px * .55))
    lo, hi = np.percentile(H, [.2, 99.8]); height = sat((H - lo) / (hi - lo)); srgb = lambda c: np.where(c < .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055)
    put = lambda a, kind, q: Image.fromarray((sat(a) * 255 + .5).astype(np.uint8)).save(os.path.join(out, f'T_Ground_{name}_{kind}.jpg'), quality=q, subsampling=0)
    put(srgb(sat(C) * (.45 + .55 * sat(ao))[..., None]), 'BaseColor', 90); put(n * .5 + .5, 'Normal', 91); put(np.dstack([sat(ao), sat(R), height]), 'ORH', 88); print(f'{name}: {t.size} m a tile, {(hi - lo) * 100:.1f} cm deep')

MAKE = dict(Sand=sand, Mud=mud, Shingle=shingle, Turf=turf, Rock=rock, Stone=stone, Wood=wood)
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if len(sys.argv) < 3 or 'Water' in sys.argv: water(out)
    for n in [a for a in sys.argv[2:] if a != 'Water'] or ([] if 'Water' in sys.argv else MAKE): save(out, n, *MAKE[n]())
