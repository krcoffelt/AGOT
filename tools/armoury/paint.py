"""Tools for painting: a sheet to draw on, brush marks, battle damage, torn cloth. The houses' arms themselves are in houses.py."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates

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


# ------------------------------------------------------------------ banners
def tatters(w, h, ppm, seed, ragged, tails=False, flying=False):
    """1 where the cloth survives: a torn free edge, a few holes, and swallow tails for a hanging banner"""
    H, W = round(h * ppm), round(w * ppm); Y, X = np.meshgrid((np.arange(H) + .5) / H, (np.arange(W) + .5) / W, indexing='ij'); n = field((H, W), (h * 14, w * 14), seed, 5); low = field((H, W), (3, 3), seed + 1, 2); free = X * w if flying else Y * h; far = w if flying else h; along = Y if flying else X
    keep = far - free - ragged * np.clip(.55 + .55 * n + .5 * low, 0.02, 9)
    if tails: keep = np.minimum(keep, far - free - .24 * h * np.clip(1 - np.abs(along - .5) / .30, 0, 1) - .012 * n)
    hole = field((H, W), (h * 5, w * 5), seed + 2, 5) + .35 * free / far; keep = np.minimum(keep, (1.52 - .10 * ragged / .05 - hole) * .06); return np.clip(keep * ppm + .5, 0, 1).astype(np.float32)
def sewn(S, seed):
    """height of the applied pieces and their stitching, from the colour borders"""
    a = S.arr(); g = np.abs(np.gradient(gaussian_filter(a.sum(2), 1.2))[0]) + np.abs(np.gradient(gaussian_filter(a.sum(2), 1.2))[1]); edge = gaussian_filter((g > .05).astype(np.float32), 2.0); lum = a @ np.array([.3, .6, .1], np.float32); k = np.random.default_rng(seed).random((a.shape[0] // 6 + 1, a.shape[1] // 6 + 1)); dash = np.kron(k > .42, np.ones((6, 6)))[:a.shape[0], :a.shape[1]]
    return np.clip(.35 + .35 * (np.abs(lum - np.median(lum)) > .03) - .35 * edge + .30 * edge * dash, 0, 1)
