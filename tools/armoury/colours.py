"""Dyes both armies for the Dance: the Greens (Levy files) in deep green with dull gold and undyed linen, the Blacks
(Wardens files) in black and charcoal with dark red. The beacon
of Oldtown goes on the Greens and the caltrop of the Footlys on the Blacks, on chests and shields.

  python colours.py              repaints the army textures, the shields and the banner cloths where they lie

Leather, bare metal, wood, skin and dirt keep their color, and every stitch and stain keeps its shade. A file that has been
dyed is left alone; to change a dye, get the undyed files back first (git show f517031:PATH). Run faces/crowd.py afterwards.
"""
import os
import sys
import numpy as np
from scipy.ndimage import binary_dilation, grey_dilation
from PIL import Image, ImageDraw, ImageFilter

ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'unreal', 'Strand', 'Art')
MARK = 'dyed for the Dance'
# hue in degrees, saturation, value: where a dye starts and ends. Then the new color in linear light at the old dye's usual
# brightness, and that brightness. Bare cloth only: what the ORM map calls metal is never touched.
TEAL = dict(hue=(150, 218), sat=(.15, 1), val=(.05, 1))
BONE = dict(hue=(35, 75), sat=(.07, .34), val=(.52, 1))
RUST = dict(hue=(-12, 19), sat=(.43, 1), val=(.13, .74))
OCHRE = dict(hue=(32.5, 62), sat=(.40, 1), val=(.20, .585))
YELLOW = dict(hue=(32.5, 62), sat=(.42, 1), val=(.585, 1))
BLACKS = [(TEAL, (.0180, .0170, .0180), .075), (BONE, (.140, .0125, .0105), .46)]
GREENS = [(OCHRE, (.0270, .0800, .0265), .145), (RUST, (.175, .158, .112), .060), (YELLOW, (.200, .128, .036), .230)]
# On painted boards and banners the field itself is green and every charge dull gold.
FIELD = dict(hue=(-12, 23), sat=(.47, 1), val=(.08, .8))
CHARGE = dict(hue=(32, 62), sat=(.28, 1), val=(.30, 1))
PAINT = [(FIELD, (.0190, .0590, .0195), .055), (CHARGE, (.235, .150, .042), .250)]
EMBLEM = dict(Wardens=(.150, .0125, .0105), Levy=(.330, .215, .062))
BOARD = (.5, .5, .75, .875)      # where the shield front lies in an army's texture


def linear(c): return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def screen(c): return np.where(c < .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def inside(x, lo, hi, soft): return np.clip((x - lo) / soft + .5, 0, 1) * np.clip((hi - x) / soft + .5, 0, 1)


def dye_mask(c, where):
    hi, lo = c.max(-1), c.min(-1)
    span = np.maximum(hi - lo, 1e-6)
    r, g, b = np.moveaxis(c, -1, 0)
    hue = np.where(hi == r, (g - b) / span, np.where(hi == g, 2 + (b - r) / span, 4 + (r - g) / span)) * 60
    hue = np.where(hue > 330, hue - 360, hue)
    return inside(hue, *where['hue'], 5) * inside(span / np.maximum(hi, 1e-6), *where['sat'], .05) * inside(hi, *where['val'], .03)


def dye(c, dyes, cloth=1., seen=None):
    """c: colors from 0 to 1 as stored; cloth: 0 where nothing may change; seen: a softer copy that decides which dye it is"""
    s = c if seen is None else seen
    light = linear(c)
    grey = light @ np.array([.2126, .7152, .0722], np.float32)
    out = light.copy()
    for where, colour, usual in dyes:
        m = dye_mask(s, where) * cloth
        shade = np.clip(grey / usual, 0, 2.6)
        out += (np.asarray(colour, np.float32) * shade[..., None] - light) * m[..., None]
    return screen(out)


def tower(d, s):
    """the beacon of Oldtown: stepped tower, gallery and flame; s is pixels per unit, the middle at 0,0"""
    P = lambda *q: d.polygon([(s * 1.25 + x * s, s * 1.25 - y * s) for x, y in q], fill=255)
    for y0, y1, w in ((-1.0, -.82, .46), (-.82, -.38, .36), (-.38, .06, .30), (.06, .38, .25)): P((-w, y0), (w, y0), (w * .94, y1), (-w * .94, y1))
    P((-.36, .38), (.36, .38), (.36, .50), (-.36, .50))
    P((-.24, .55), (.24, .55), (.30, .74), (.13, .86), (.10, 1.10), (-.03, .92), (-.12, 1.02), (-.29, .76))


def caltrop(d, s):
    """the caltrop of the Footlys: three spikes down and one up"""
    P = lambda *q: d.polygon([(s * 1.25 + x * s, s * 1.25 - y * s) for x, y in q], fill=255)
    P((-.24, .02), (-.07, .55), (0, 1.0), (.07, .55), (.24, .02))
    P((-.06, .24), (-.55, -.22), (-1.0, -.62), (-.46, -.44), (.10, -.24))
    P((.06, .24), (.55, -.22), (1.0, -.62), (.46, -.44), (-.10, -.24))
    P((-.17, -.10), (-.05, -.50), (0, -.72), (.05, -.50), (.17, -.10))


def charge(draw, x, y, size):
    """how much of the emblem covers each point; x to the right and y up in metres from its middle, size half its height"""
    im = Image.new('L', (1000, 1000))
    draw(ImageDraw.Draw(im), 400)
    im = np.asarray(im.filter(ImageFilter.GaussianBlur(2)), np.float32) / 255
    i, j = (500 - y / size * 400).astype(int), (500 + x / size * 400).astype(int)
    ok = (i >= 0) & (i < 1000) & (j >= 0) & (j < 1000)
    return np.where(ok, im[i.clip(0, 999), j.clip(0, 999)], 0)


def chest(army, kind, size):
    """for each pixel of the army's texture, where on a man's chest it lies"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'faces'))
    import smesh
    v, f = smesh.read(f'{army}_{kind}_coat')
    q = v[f]
    p, uv = q[:, :, smesh.P], q[:, :, smesh.UV] * size
    keep = (q[:, :, smesh.N][:, :, 2].min(1) > .15) & (np.abs(p[:, :, 0]).max(1) < .20) & (p[:, :, 1].min(1) > 1.10) & (p[:, :, 1].max(1) < 1.47) & (uv[:, :, 1].max(1) < size / 2)
    where = np.full((size, size, 2), np.nan, np.float32)
    for a, b in zip(uv[keep], p[keep]):
        lo, hi = np.floor(a.min(0)).astype(int) - 1, np.ceil(a.max(0)).astype(int) + 2
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        m = np.array([a[1] - a[0], a[2] - a[0]]).T
        if abs(np.linalg.det(m)) < 1e-9: continue
        s, t = np.linalg.inv(m) @ np.stack([X.ravel() - a[0, 0], Y.ravel() - a[0, 1]])
        ok = (s > -.03) & (t > -.03) & (s + t < 1.03)
        spot = b[0] + s[:, None] * (b[1] - b[0]) + t[:, None] * (b[2] - b[0])
        where[(Y.ravel()[ok] - .5).astype(int), (X.ravel()[ok] - .5).astype(int)] = spot[ok][:, :2]
    return where


def new_arms(army, a, soft):
    """Takes the old badge off chests and shields, before dyeing. Returns the places for the new one."""
    size = a.shape[0]
    old, field = (BONE, TEAL) if army == 'Wardens' else (CHARGE, FIELD)
    draw, places = (caltrop, []) if army == 'Wardens' else (tower, [])
    def kind_of(box, dyes): return [dye_mask(soft[box] / np.float32(255), d) for d in dyes]
    for kind in ('swordsman', 'spearman'):
        where = chest(army.lower(), kind, size)
        on = np.isfinite(where[..., 0])
        rows, cols = np.where(on.any(1))[0], np.where(on.any(0))[0]
        if not len(rows): continue
        box = np.s_[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        w, inside_ = where[box], on[box]
        near = inside_ & (np.hypot(w[..., 0], (w[..., 1] - 1.29) * .9) < .135)
        if army == 'Wardens': badge = near & (kind_of(box, [BONE])[0] > .3)
        else: badge = near & ((kind_of(box, [RUST])[0] > .3) | (np.hypot(w[..., 0], w[..., 1] - 1.29) < .10) & (kind_of(box, [YELLOW])[0] > .3))
        base = inside_ & ~badge & (kind_of(box, [TEAL if army == 'Wardens' else OCHRE])[0] > .6)
        print(army, kind, 'badge pixels', badge.sum(), 'cloth', base.sum(), 'middle', w[badge].mean(0) if badge.any() else None)
        if base.sum() < 2000: continue
        badge = binary_dilation(badge, iterations=max(2, size // 700)) & inside_
        a[box][badge] = np.median(a[box][base], 0)
        cover = charge(draw, np.nan_to_num(-w[..., 0], nan=9), np.nan_to_num(w[..., 1] - 1.285, nan=9), .115)
        places.append((box, cover))
    x0, y0, x1, y1 = (int(q * size) for q in BOARD)
    box = np.s_[y0:y1, x0:x1]
    was, ground = kind_of(box, [old, field])
    paint = ground > .5
    was = grey_dilation(was, size=(max(3, size // 450),) * 2)
    # old charge counts as painted only inside the painted field: bare wood is much the same colour
    a[box][was > .3] = np.median(a[box][paint], 0) * (.75 + .25 * soft[box][was > .3].max(-1, keepdims=True) / 200.)
    painted = np.maximum(ground, was)
    y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32) / size
    middle = (.7225, .69)[army == 'Levy']
    places.append((box, charge(draw, (x - .625) * 3.02, (middle - y) * 3.02, .30) * np.clip(painted * 1.3, 0, 1)))
    return places


def repaint(path, dyes, metal=None, army=None):
    im = Image.open(path)
    if MARK in str(im.info.get('comment', b'')) + str(im.info.get('Comment', '')):
        print(os.path.basename(path), 'is dyed already')
        return
    a = np.asarray(im).copy()
    cloth = np.asarray(Image.open(metal).resize(im.size))[..., 2] / np.float32(255) if metal else None
    soft = np.asarray(im.convert('RGB').filter(ImageFilter.GaussianBlur(im.width / 2200)))
    places = new_arms(army, a, soft) if army else []
    if army: soft = np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(im.width / 2200)))
    for y in range(0, a.shape[0], 512):
        c, s = a[y:y + 512, :, :3] / np.float32(255), soft[y:y + 512] / np.float32(255)
        keep = 1. if cloth is None else np.clip((.5 - cloth[y:y + 512]) / .2 + .5, 0, 1)
        a[y:y + 512, :, :3] = np.clip(dye(c, dyes, keep, s) * 255 + .5, 0, 255).astype(np.uint8)
        if army == 'Levy':
            x0, y0, x1, y1 = (int(q * a.shape[0]) for q in BOARD)
            if y0 <= y < y1: a[y:y + 512, x0:x1, :3] = np.clip(dye(c, PAINT, 1., s) * 255 + .5, 0, 255).astype(np.uint8)[:, x0:x1]
    for box, cover in places:
        c = linear(a[box] / np.float32(255))
        grey = c @ np.array([.2126, .7152, .0722], np.float32)
        ground = np.median(grey[cover > .5])
        c += (np.asarray(EMBLEM[army], np.float32) * np.clip(grey / ground, .35, 1.6)[..., None] - c) * cover[..., None] * .94
        a[box] = np.clip(screen(c) * 255 + .5, 0, 255).astype(np.uint8)
    out = Image.fromarray(a)
    if path.endswith('.png'):
        from PIL.PngImagePlugin import PngInfo
        note = PngInfo()
        note.add_text('Comment', MARK)
        out.save(path, pnginfo=note)
    else: out.save(path, quality=93, subsampling=0, comment=MARK)
    print(os.path.basename(path), 'dyed', flush=True)


if __name__ == '__main__':
    for army, dyes in (('Wardens', BLACKS), ('Levy', GREENS)):
        base = os.path.join(ART, 'Textures', f'T_{army}_')
        repaint(base + 'BaseColor.jpg', dyes, base + 'ORM.jpg', army)
    arms = os.path.join(ART, 'Arms', 'Textures')
    for f in sorted(os.listdir(arms)):
        if not f.endswith(('BaseColor.jpg', 'BaseColor.png')) or 'Arms_' in f: continue
        repaint(os.path.join(arms, f), PAINT if 'levy' in f.lower() else BLACKS)
