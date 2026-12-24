"""Tileable relief maps and cutout sprays for the strand. Run with numpy, scipy and Pillow."""
from pathlib import Path
from math import sin, cos, pi
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt

OUT = Path(__file__).resolve().parents[2] / 'unreal/Strand/Art/Field'
N = 1024
v, u = np.mgrid[:N, :N].astype('f') / N
rng = np.random.default_rng(4271)


def noise(x, y=None, s=u, t=v):
    y = y or x
    return map_coordinates(rng.standard_normal((y, x), dtype='f'), [t*y, s*x], mode='grid-wrap')


def fbm(x, y, s=u, t=v):
    return sum(noise(x << i, y << i, s, t) * .64**i for i in range(5))


def blend(a, b, mask):
    return np.array(a) + (np.array(b) - a) * np.clip(mask, 0, 1)[..., None]


def save(name, color, height, relief):
    # DirectX tangent normals. Height derivatives wrap at the texture seam.
    dx, dy = [(np.roll(height, 1, axis) - np.roll(height, -1, axis)) * relief for axis in (1, 0)]
    n = np.stack([dx, dy, np.ones_like(dx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    for suffix, pixels in [('Normal', 127.5 + n*127.5), ('BaseColor', color)]:
        Image.fromarray(pixels.clip(0, 255).astype('uint8')).save(OUT / f'T_{name}_{suffix}.png')


def bark():
    s = u + .009*fbm(4, 6) + .0018*noise(24, 30)
    plates = fbm(26, 6, s)
    splits = np.exp(-np.abs(plates)*5)
    grain = fbm(116, 15, s)
    height = .38*np.abs(plates) - .53*splits + .12*grain + .06*noise(440)
    color = blend([74, 57, 45], [147, 133, 108], .45 + .18*fbm(7, 5) + .2*height)
    color *= (.91 + .10*grain - .52*splits + .08*noise(830))[..., None]
    save('Furrow', color, height, 1.35)


def stone():
    warp = .011*fbm(5, 6)
    lamina = fbm(7, 42, u, v + warp)
    seams = np.exp(-np.abs(fbm(4, 6, u+warp, v+warp))*19)
    veins = np.exp(-np.abs(noise(6, 8, u-warp, v+warp))*65)
    grit = fbm(64, 64)
    height = .44*lamina + .19*grit - seams + .09*noise(865)
    color = blend([66, 70, 74], [153, 144, 125], .55 + .16*fbm(5, 6) + .13*lamina)
    color = blend(color, [145, 141, 80], (noise(11) + .37*grit - 1.52)*2.6)
    color += (grit*10 + noise(800)*9 - seams*42 + veins*60)[..., None]
    save('Slate', color, height, .87)


def strand():
    # A 2 m repeat. Wavelets, broken shell fans and flint flakes sit in the same relief.
    ripples = np.sin((v*17 + u*4 + fbm(3, 3)*.29)*2*pi)
    grit = noise(780) + .62*noise(390) + .58*noise(184)
    h = .67*ripples + .23*fbm(13, 13) + .084*grit
    tone = 155 + 15*grit + 8*ripples + 7*fbm(9, 7)
    color = tone[..., None] * [1.04, .96, .85]
    for _ in range(1850):
        x, y = rng.integers(0, N, 2)
        r = min(18, 1.3 + rng.exponential(3.3))
        d = int(r*1.4) + 2
        j, i = np.mgrid[-d:d+1, -d:d+1]
        area = ((j+y) % N, (i+x) % N)
        a = rng.uniform(-pi, pi)
        p, q = (i*cos(a) + j*sin(a))/r, (j*cos(a) - i*sin(a))/r*rng.uniform(1.05, 2)
        shell = rng.random() < .22
        theta = np.arctan2(q, p+1)
        depth = 1-p*p-q*q + .07*np.cos(7*theta+a)
        if shell:
            depth = np.minimum(depth, 1+p-np.abs(q)) + .075*np.cos(theta*28)
        shape = np.sqrt(depth.clip(0))
        h[area] += shape * r*.19 - .16*np.exp(-np.abs(depth)*5)
        pigment = [221, 203, 174] if shell else rng.choice([[69, 60, 54], [98, 98, 93], [151, 118, 80]])
        color[area] = blend(color[area], pigment*(.67 + .41*shape[..., None]), depth*6)
    save('Shells', color, gaussian_filter(h, .52, mode='wrap'), .82)


def spray(gorse):
    # Recursively draw lateral shoots, then individual needles or flowering tips.
    r = Random(827 if gorse else 391)
    im = Image.new('RGBA', (N, N))
    draw = ImageDraw.Draw(im)

    def shoot(x, y, angle, length, level):
        count = [11, 8, 12][level]
        bend = r.uniform(-.4, .4)
        shade = r.uniform(.68, 1.22)
        for k in range(count):
            t = k/count
            a = angle + bend*(t-.5) + r.uniform(-.08, .08)
            nx, ny = x + length/count*sin(a), y - length/count*cos(a)
            draw.line((x, y, nx, ny), (78, 64, 39), max(2, int((1-.82*t)*[3, 8, 22][level])))
            for sign in (-1, 1):
                if level and k < count-1:
                    spread = r.uniform(.64, 1.28)*(1-.45*t)
                    size = length * r.uniform(.21, .52) * (1-.78*t*t)
                    if r.random() < .16:
                        continue
                    shoot(nx, ny, a + sign*spread, size, level-1)
                else:
                    b = a + sign*r.uniform(.1, 1.26)
                    m = r.uniform(10, 32)
                    c = (81, 102, 45) if gorse else (62, 89, 67)
                    gain = shade*(.55+.68*t)*r.uniform(.8, 1.3)
                    draw.line((x, y, x+sin(b)*m, y-cos(b)*m), tuple(int(f*gain) for f in c), r.randint(2, 5))
            x, y = nx, ny
        if gorse and level == 0 and r.random() < .36:
            for _ in range(5):
                x1, y1 = x+r.uniform(-14, 14), y+r.uniform(-10, 10)
                draw.ellipse((x1-8, y1-6, x1+7, y1+7), (r.randint(198, 255), r.randint(131, 203), 31))

    shoot(N/2, N-8, 0, 810, 2)
    # Extend colour into transparent pixels to avoid dark fringes at lower mips.
    a = np.array(im)
    nearest = distance_transform_edt(a[..., 3] == 0, return_distances=False, return_indices=True)
    a[..., :3] = a[tuple(nearest)][..., :3]
    Image.fromarray(a).save(OUT / ('T_Gorse.png' if gorse else 'T_Pine.png'))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    bark()
    stone()
    strand()
    spray(False)
    spray(True)
