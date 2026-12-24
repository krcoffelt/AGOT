"""Makes the battle's effect textures, unreal/Strand/Art/Textures/T_Fx_*.png. Everything in them is simulated here; nothing is bought.

    python3 tools/effects/make_sheets.py            (needs numpy, pillow and g++; about eight minutes)
    python3 tools/effects/make_sheets.py drops      only the sheet of mud, water and blood
"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Art', 'Textures')
SIZE, TILE = 2048, 256


def gas(names):
    with tempfile.TemporaryDirectory() as tmp:
        exe = os.path.join(tmp, 'gas'); subprocess.run(['g++', '-std=c++17', '-O3', '-march=native', '-ffast-math', '-fopenmp', os.path.join(HERE, 'gas.cpp'), '-o', exe], check=True)
        jobs = [(n, subprocess.Popen([exe, n, os.path.join(tmp, n), {'column': '76', 'wisp': '104'}.get(n, '128')])) for n in names]
        for n, j in jobs:
            if j.wait(): raise SystemExit(f'{n} failed')
        for n in names: save_gas(n, os.path.join(tmp, n))


def save_gas(name, path):
    a = np.fromfile(path, np.uint8).reshape(-1, SIZE, 4)
    if name not in ('burst', 'flame'): Image.fromarray(a).save(os.path.join(OUT, f'T_Fx_{name.capitalize()}.png'))
    else: Image.fromarray(a[..., :3]).save(os.path.join(OUT, f'T_Fx_{name.capitalize()}.png'))


def drops():
    """Four different throws of liquid, 16 frames each: R and G the slope of the surface, B how thick it is, A cover."""
    sheet = np.zeros((SIZE, SIZE, 4), np.uint8); sheet[..., :2] = 128; g = (np.arange(TILE) + 0.5) / TILE * 2 - 1
    for v in range(4):
        r = np.random.default_rng(50 + v); parts = []
        for _ in range(46):      # each strand is a string of drops thrown together that stretches and breaks up
            a = r.normal(0, 0.62); s = r.uniform(0.45, 1.25); way = np.array([np.sin(a), np.cos(a)]) * s; n = r.integers(5, 13); big = r.uniform(0.011, 0.032)
            for k in range(n): f = k / n; parts.append((*(way * (0.35 + 0.65 * f) + r.normal(0, 0.035, 2)), big * (0.45 + 0.75 * f) * r.uniform(0.6, 1.2), r.uniform(0.7, 1)))
        for _ in range(190): a = r.normal(0, 0.95); s = r.uniform(0.3, 1.6); parts.append((np.sin(a) * s, np.cos(a) * s, r.uniform(0.006, 0.02), r.uniform(0.6, 1)))
        for f in range(16):
            t = (f + 0.6) / 16; field = np.zeros((TILE, TILE))
            for vx, vy, size, last in parts:
                if t > last + 0.12: continue
                x = vx * t * 0.95; y = -0.72 + vy * t * 1.75 - 1.15 * t * t; dx, dy = vx * 0.95, vy * 1.75 - 2.3 * t; sp = np.hypot(dx, dy) + 1e-6; ux, uy = dx / sp, dy / sp; w = size * (1.25 - 0.55 * t) * min(1, (last + 0.12 - t) * 7); long = w * (1.2 + 1.5 * sp * (1 - 0.5 * t))
                px, py = (x + 1) * TILE / 2, (1 - y) * TILE / 2; rad = int(long * TILE / 2 * 2.4) + 3; x0, x1, y0, y1 = max(0, int(px) - rad), min(TILE, int(px) + rad), max(0, int(py) - rad), min(TILE, int(py) + rad)
                if x0 >= x1 or y0 >= y1: continue
                X, Y = np.meshgrid(g[x0:x1] - x, -g[y0:y1] - y); al, ac = (X * ux + Y * uy) / long, (Y * ux - X * uy) / w; field[y0:y1, x0:x1] += np.exp(-1.6 * (al * al + ac * ac)) * w * 14
            edge = np.clip((1 - np.maximum(np.abs(g)[None, :], np.abs(g)[:, None])) * 12, 0, 1); field *= edge; cover = np.clip((field - 0.16) / 0.16, 0, 1); thick = np.sqrt(np.clip(field - 0.12, 0, 1.4) / 1.4); gy, gx = np.gradient(thick)
            i = v * 16 + f; Y, X = i // 8 * TILE, i % 8 * TILE; o = np.stack([0.5 - gx * 3.2, 0.5 + gy * 3.2, thick, cover], -1); sheet[Y:Y + TILE, X:X + TILE] = (np.clip(o, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(sheet).save(os.path.join(OUT, 'T_Fx_Drops.png'))


if __name__ == '__main__':
    want = sys.argv[1:] or ['burst', 'flame', 'smoke', 'column', 'wisp', 'drops']
    if 'drops' in want: drops()
    if [w for w in want if w != 'drops']: gas([w for w in want if w != 'drops'])
