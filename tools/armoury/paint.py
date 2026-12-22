"""Original heraldry and battle damage, drawn as pictures.

Merrow Wardens: a lantern, sea waves and tally marks in bone on teal. Harrow Levy: furrows, the harrow frame, a corn sheaf
and the plough blade in ochre on rust. Nothing here is taken from a real or fictional house.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates

TEAL, DEEP, BONE, BRONZE = (22, 78, 82), (13, 46, 54), (178, 163, 130), (150, 104, 48)
RUST, DARK, OCHRE, STRAW = (98, 36, 23), (50, 24, 17), (136, 99, 52), (160, 138, 96)


def lin(c): c = np.asarray(c, float) / 255; return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def field(shape, cells, seed, octaves=4):
    """smooth noise around 0, about -1..1"""
    rng = np.random.default_rng(seed); out = np.zeros(shape); amp = 1.
    for o in range(octaves):
        c = [max(2, int(np.ceil(q * 2 ** o))) for q in np.broadcast_to(cells, 2)]; g = rng.normal(0, 1, (c[0] + 3, c[1] + 3)).astype(np.float32); y = np.linspace(1, c[0] + 1, shape[0]); x = np.linspace(1, c[1] + 1, shape[1])
        out += amp * map_coordinates(g, np.meshgrid(y, x, indexing='ij'), order=1 if o else 3, mode='nearest'); amp *= .5
    return out / out.std() * .5


class Sheet:
    """a drawing in metres, x right and y up, centred on the origin"""
    def __init__(self, w, h, ppm, ground):
        self.w, self.h, self.ppm = w, h, ppm; self.im = Image.new('RGB', (round(w * ppm), round(h * ppm)), ground); self.d = ImageDraw.Draw(self.im)
    def at(self, pts): p = np.atleast_2d(np.asarray(pts, float)); return [((x + self.w / 2) * self.ppm, (self.h / 2 - y) * self.ppm) for x, y in p]
    def poly(self, pts, c): self.d.polygon(self.at(pts), fill=c)
    def line(self, pts, width, c):
        q = self.at(pts); self.d.line(q, fill=c, width=max(1, round(width * self.ppm)), joint='curve'); r = width * self.ppm / 2
        for x, y in (q[0], q[-1]): self.d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    def disc(self, x, y, r, c): (a, b), = self.at((x, y)); r *= self.ppm; self.d.ellipse([a - r, b - r, a + r, b + r], fill=c)
    def ring(self, x, y, r, width, c): a = np.linspace(0, 2 * np.pi, 181); self.line(np.c_[x + np.sin(a) * r, y + np.cos(a) * r], width, c)
    def arr(self): return np.asarray(self.im, np.float32) / 255


# ------------------------------------------------------------------ charges: (x, y) is the middle, s half the height
def lantern(S, x, y, s, c, ground, rays=8, glow=None):
    """the Wardens' storm lantern: ring, hood, caged light and foot"""
    P = lambda *q: [(x + a * s, y + b * s) for a, b in q]
    S.ring(x, y + .86 * s, .10 * s, .045 * s, c); S.poly(P((-.07, .76), (.07, .76), (.12, .66), (-.12, .66)), c); S.poly(P((-.15, .66), (.15, .66), (.44, .36), (.50, .27), (-.50, .27), (-.44, .36)), c)
    S.poly(P((-.40, .27), (.40, .27), (.36, -.56), (-.36, -.56)), c); S.poly(P((-.52, -.56), (.52, -.56), (.56, -.70), (-.56, -.70)), c); S.poly(P((-.42, -.70), (.42, -.70), (.34, -.80), (-.34, -.80)), c)
    for a, b in ((-.32, -.055), (.055, .32)): S.poly(P((a, .19), (b, .19), (b * .95, -.48), (a * .95, -.48)), glow or ground)
    t = np.linspace(0, 1, 20); f = np.r_[np.c_[.115 * np.sin(np.pi * t ** .75) , -.36 + .46 * t], np.c_[-.115 * np.sin(np.pi * t[::-1] ** .75), -.36 + .46 * t[::-1]]]; S.poly([(x + a * s, y + b * s) for a, b in f], c)
    for q in range(rays):
        a = (q + .5) / rays * 2 * np.pi
        if abs(np.sin(a)) < .3 or np.cos(a) < -.7: continue
        d = np.array([np.sin(a), np.cos(a)]); n = np.array([d[1], -d[0]]); r0, r1 = (.78, 1.08) if q % 2 else (.74, .98); S.poly([np.array([x, y - .08 * s]) + (d * r + n * w) * s for r, w in ((r0, -.030), (r1, -.055), (r1, .055), (r0, .030))], c)
def wave(S, y, x0, x1, amp, length, width, c, phase=0.): x = np.linspace(x0, x1, 240); t = (x / length + phase) % 1; S.line(np.c_[x, y + amp * (np.abs(np.sin(np.pi * t)) ** .7 * 2 - 1)], width, c)
def harrow(S, x, y, s, c):
    """the Levy's harrow: a slanted frame with iron teeth, seen from above"""
    for k in np.linspace(-1, 1, 4): S.line([(x + k * .62 * s - .16 * s, y - .62 * s), (x + k * .62 * s + .16 * s, y + .62 * s)], .085 * s, c)
    for k in np.linspace(-1, 1, 3): S.line([(x - .80 * s + k * .14 * s, y + k * .50 * s), (x + .80 * s + k * .14 * s, y + k * .50 * s)], .085 * s, c)
    for k in np.linspace(-1, 1, 4): q = x + k * .62 * s - .16 * s; S.poly([(q - .075 * s, y - .62 * s), (q + .075 * s, y - .62 * s), (q - .03 * s, y - .98 * s)], c)
    S.ring(x + .14 * s, y + .82 * s, .13 * s, .07 * s, c)
def furrows(S, x, y, s, c, n=3, w=.17, lean=.28):
    t = np.linspace(-1, 1, 90)
    for k in np.linspace(-.52, .52, n): S.line(np.c_[x + t * s * np.sqrt(max(.1, 1 - k * k)) * .96, y + (k + lean * t + .09 * np.sin(t * 3.4 + k)) * s], w * s, c)
def sheaf(S, x, y, s, c, band):
    for k in np.linspace(-1, 1, 9):
        t = np.linspace(0, 1, 30); X = x + s * k * (.20 + .62 * np.abs(t - .42) ** 1.25 * 1.4) ; Y = y + s * (-.92 + 1.62 * t - .10 * abs(k) * t); S.line(np.c_[X, Y], .035 * s, c)
        d = np.array([X[-1] - X[-5], Y[-1] - Y[-5]]); d /= np.linalg.norm(d); m = np.array([d[1], -d[0]]); e = np.array([X[-1], Y[-1]])
        for j in range(5):
            for g in (-1, 1): b = e + d * s * (.055 * j - .06); S.poly([b, b + (m * g * .055 + d * .055) * s, b + d * .115 * s], c)
    S.poly([(x - .25 * s, y - .30 * s), (x + .25 * s, y - .30 * s), (x + .25 * s, y - .16 * s), (x - .25 * s, y - .16 * s)], band)
def ploughshare(S, x, y, s, c): S.poly([(x + a * s, y + b * s) for a, b in ((-.52, .82), (.05, .95), (.50, .72), (.42, .1), (.02, -.98), (-.22, -.35), (-.46, .15))], c)


def hand_painted(S, seed, wobble=.0016, streak=.10):
    """uneven edges and brush marks, as a man with a pot of paint would leave them"""
    a = S.arr(); h, w = a.shape[:2]; k = 40 * S.w; dx, dy = (field((h, w), (k * h / w, k), seed + q, 3) * wobble * S.ppm for q in (0, 1)); Y, X = np.meshgrid(np.arange(h), np.arange(w), indexing='ij')
    a = np.stack([map_coordinates(a[..., c], [Y + dy, X + dx], order=1, mode='nearest') for c in range(3)], -1); b = field((h, w), (14 * S.h, 420 * S.w), seed + 5, 2) * .6 + field((h, w), (5 * S.h, 5 * S.w), seed + 6, 3) * .6
    return np.clip(a * (1 + streak * b)[..., None], 0, 1)

def damage(w, h, ppm, seed, cuts=26, holes=3, gouges=8):
    """depth 0..1 of sword cuts, arrow holes and gouges over a w by h face"""
    H, W = round(h * ppm), round(w * ppm); out = np.zeros((H, W), np.float32); rng = np.random.default_rng(seed)
    def stroke(cx, cy, ang, L, wd, dp, bow=0.):
        r = L / 2 + wd; x0, x1 = (int(np.clip((q + w / 2) * ppm, 0, W)) for q in (cx - r, cx + r)); y0, y1 = (int(np.clip((h / 2 - q) * ppm, 0, H)) for q in (cy + r, cy - r))
        if x1 <= x0 or y1 <= y0: return
        Y, X = np.meshgrid(h / 2 - (np.arange(y0, y1) + .5) / ppm - cy, (np.arange(x0, x1) + .5) / ppm - w / 2 - cx, indexing='ij'); u = X * np.cos(ang) + Y * np.sin(ang); v = -X * np.sin(ang) + Y * np.cos(ang) + bow * u * u; t = np.clip(np.abs(u) / (L / 2), 0, 1); wide = wd / 2 * (1 - t ** 3); d = np.clip(1 - np.abs(v) / np.maximum(wide, 1e-6), 0, 1) * dp * (1 - t ** 4); out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], d)
    for _ in range(cuts): stroke(rng.uniform(-.45, .45) * w, rng.uniform(-.40, .48) * h, rng.choice([-.8, .7, 1.2, -.3]) + rng.normal(0, .35), rng.gamma(2.2, .035) + .02, rng.uniform(.0016, .0042), rng.uniform(.35, 1), rng.normal(0, .8))
    for _ in range(gouges): stroke(rng.uniform(-.42, .42) * w, rng.uniform(-.42, .42) * h, np.pi / 2 + rng.normal(0, .12), rng.uniform(.02, .07), rng.uniform(.004, .011), rng.uniform(.4, .9))
    for _ in range(holes):
        x, y = rng.uniform(-.33, .33) * w, rng.uniform(-.33, .33) * h
        stroke(x, y, np.pi / 2, .011, .012, 1.); stroke(x, y, np.pi / 2 + rng.normal(0, .05), rng.uniform(.05, .11), .0022, .8)
    return out

def save(a, path): Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(path); return path


# ------------------------------------------------------------------ shield faces
def warden_round(v, ppm=2000):
    S = Sheet(.82, .82, ppm, TEAL)
    if v == 0: S.ring(0, 0, .335, .017, BONE); lantern(S, 0, .0, .275, BONE, TEAL, 14)
    elif v == 1:
        S.poly([(-.5, .5), (.5, .5), (.5, 0), (-.5, 0)], BONE); S.d.rectangle([0, S.im.height * .5, S.im.width, S.im.height], fill=TEAL)
        lantern(S, 0, .215, .15, TEAL, BONE, 0); [wave(S, y, -.45, .45, .013, .115, .017, BONE, q * .5) for q, y in enumerate((-.13, -.20, -.27))]
    elif v == 2:
        for q in range(8): a = q * np.pi / 4; S.poly([(0, 0)] + [(np.sin(a + b) * .6, np.cos(a + b) * .6) for b in (0, .2, .4)], BONE)
        S.disc(0, 0, .165, DEEP); S.ring(0, 0, .165, .012, BONE); S.ring(0, 0, .372, .022, DEEP)
    else: S.ring(0, 0, .30, .012, BONE); S.ring(0, 0, .27, .006, BONE); [S.line([(np.sin(a) * .315, np.cos(a) * .315), (np.sin(a) * .355, np.cos(a) * .355)], .009, BONE) for a in np.arange(5) * .13 - 2.2]
    return S
def warden_kite(v, ppm=1900):
    S = Sheet(.64, 1.08, ppm, TEAL)
    if v == 0: lantern(S, 0, .235, .215, BONE, TEAL, 14); [wave(S, y, -.4, .4, .013, .115, .017, BONE, q * .5) for q, y in enumerate((-.13, -.20, -.27, -.34, -.41))]
    elif v == 1: S.poly([(0, .6), (.4, .6), (.4, -.6), (0, -.6)], BONE); lantern(S, 0, .12, .24, BRONZE, DEEP, 0)
    elif v == 2: S.poly([(-.4, .17), (.4, .17), (.4, .05), (-.4, .05)], BONE); lantern(S, .0, -.17, .15, BONE, TEAL, 0); [S.disc(x, .30, .030, BONE) for x in (-.12, 0, .12)]
    else: [S.poly([(-.4, y), (.4, y + .30), (.4, y + .37), (-.4, y + .07)], BONE) for y in (-.60, -.38, -.16, .06, .28)]
    return S
def levy_round(v, ppm=2000):
    S = Sheet(.76, .76, ppm, RUST)
    if v == 0: furrows(S, 0, 0, .36, OCHRE)
    elif v == 1: S.poly([(0, .5), (.5, .5), (.5, -.5), (0, -.5)], OCHRE); harrow(S, 0, 0, .27, DARK)
    elif v == 2:
        for i in range(-3, 3):
            for j in range(-3, 3):
                if (i + j) % 2: S.poly([(i * .13, j * .13), (i * .13 + .13, j * .13), (i * .13 + .13, j * .13 + .13), (i * .13, j * .13 + .13)], STRAW)
    else: S.im.paste(OCHRE, [0, 0, *S.im.size]); ploughshare(S, 0, 0, .27, DARK); S.ring(0, 0, .325, .022, RUST)
    return S
def levy_board(v, ppm=1900):
    S = Sheet(.54, .82, ppm, OCHRE)
    if v == 0: S.poly([(-.3, .5), (.3, .5), (.3, -.5), (-.3, -.5)], RUST); sheaf(S, 0, 0, .33, STRAW, DARK)
    elif v == 1: harrow(S, 0, .02, .25, RUST); [S.line([(-.3, y), (.3, y)], .022, RUST) for y in (.33, -.33)]
    elif v == 2: S.im.paste(STRAW, [0, 0, *S.im.size]); [S.poly([(-.3, y), (0, y + .13), (.3, y), (.3, y + .08), (0, y + .21), (-.3, y + .08)], RUST) for y in (-.45, -.27, -.09, .09, .27)]
    else: S.im.paste(DARK, [0, 0, *S.im.size]); furrows(S, 0, 0, .30, OCHRE, 4, .12, .5)
    return S

def marr_face(v=0, ppm=2000):
    S = Sheet(.84, .84, ppm, DEEP); S.ring(0, 0, .368, .010, BRONZE); S.ring(0, 0, .302, .010, BRONZE)
    for q in range(16): a = (q + .5) / 16 * 2 * np.pi; d = np.array([np.sin(a), np.cos(a)]); n = np.array([d[1], -d[0]]); S.poly([d * r + n * w for r, w in ((.125, -.006), (.285, -.020), (.285, .020), (.125, .006))], BONE if q % 2 else TEAL)
    S.disc(0, 0, .150, DEEP); return S
def roe_face(v=0, ppm=2000):
    S = Sheet(.83, .83, ppm, DARK); [S.poly([(-.5, y - .10), (0, y + .02), (.5, y - .10), (.5, y - .03), (0, y + .09), (-.5, y - .03)], c) for y, c in ((.36, OCHRE), (.20, RUST), (.04, OCHRE), (-.12, RUST), (-.28, OCHRE))]; return S


# ------------------------------------------------------------------ banners
def warden_cloth(v, ppm=1000):
    W, H = ((.72, 1.45), (1.10, 2.10))[v]; S = Sheet(W, H, ppm, TEAL)
    if v == 0: S.poly([(-W / 2 + .035, H / 2 - .04), (W / 2 - .035, H / 2 - .04), (W / 2 - .035, -H / 2), (-W / 2 + .035, -H / 2)], DEEP); lantern(S, 0, .24, .27, BONE, DEEP, 14); [wave(S, y, -.3, .3, .017, .12, .022, BONE, q * .5) for q, y in enumerate((-.20, -.285, -.37))]
    else: S.poly([(-W, H), (W, H), (W, .42), (-W, .42)], BONE); [lantern(S, x, .73, .17, TEAL, BONE, 0) for x in (-.33, 0, .33)]; lantern(S, 0, -.08, .37, BONE, TEAL, 14); [wave(S, y, -.6, .6, .022, .157, .028, BONE, q * .5) for q, y in enumerate((-.60, -.70, -.80))]
    return S
def levy_cloth(v, ppm=900):
    W, H = ((1.25, .85), (1.75, 1.20))[v]; S = Sheet(W, H, ppm, RUST)
    if v == 0: S.poly([(-W, H), (-.32, H), (-.32, -H), (-W, -H)], OCHRE); furrows(S, .16, 0, .34, STRAW, 3, .16)
    else: S.poly([(-W, -.2), (W, -.2), (W, -H), (-W, -H)], OCHRE); harrow(S, -.12, .10, .36, STRAW); [furrows(S, x, -.42, .15, RUST, 2, .2, .2) for x in (-.6, -.15, .3)]
    return S
def tatters(w, h, ppm, seed, ragged, tails=False, flying=False):
    """1 where the cloth survives: a torn free edge, a few holes, and swallow tails for a hanging banner"""
    H, W = round(h * ppm), round(w * ppm); Y, X = np.meshgrid((np.arange(H) + .5) / H, (np.arange(W) + .5) / W, indexing='ij'); n = field((H, W), (h * 14, w * 14), seed, 5); low = field((H, W), (3, 3), seed + 1, 2); free = X * w if flying else Y * h; far = w if flying else h; along = Y if flying else X
    keep = far - free - ragged * np.clip(.55 + .55 * n + .5 * low, 0.02, 9)
    if tails: keep = np.minimum(keep, far - free - .24 * h * np.clip(1 - np.abs(along - .5) / .30, 0, 1) - .012 * n)
    hole = field((H, W), (h * 5, w * 5), seed + 2, 5) + .35 * free / far; keep = np.minimum(keep, (1.42 - .10 * ragged / .05 - hole) * .06); return np.clip(keep * ppm + .5, 0, 1).astype(np.float32)
def sewn(S, seed):
    """height of the applied pieces and their stitching, from the colour borders"""
    a = S.arr(); g = np.abs(np.gradient(gaussian_filter(a.sum(2), 1.2))[0]) + np.abs(np.gradient(gaussian_filter(a.sum(2), 1.2))[1]); edge = gaussian_filter((g > .05).astype(np.float32), 2.0); lum = a @ np.array([.3, .6, .1], np.float32); k = np.random.default_rng(seed).random((a.shape[0] // 6 + 1, a.shape[1] // 6 + 1)); dash = np.kron(k > .42, np.ones((6, 6)))[:a.shape[0], :a.shape[1]]
    return np.clip(.35 + .35 * (np.abs(lum - np.median(lum)) > .03) - .35 * edge + .30 * edge * dash, 0, 1)
