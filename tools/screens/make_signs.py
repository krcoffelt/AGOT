#!/usr/bin/env python3
"""Draws every sign the screens use into one white picture with see-through edges; the game colours it.

    python3 tools/screens/make_signs.py        (needs cairosvg, numpy and Pillow)

Writes unreal/Strand/Content/StrandData/screens/signs.png and signs.csv (name, x, y, width, height in pixels, corner).
To change an army's emblem, change emblem_0 or emblem_1 here. Each emblem has a second layer, _light, which is drawn in the lamp colour.
"""
import io, os
import cairosvg, numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(__file__), '../../unreal/Strand/Content/StrandData/screens')
SIZE, PAD = 1024, 8

def lines(d, w=2.6): return f'<g fill="none" stroke="#fff" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round">{d}</g>'
def cross(a, b, w): return ''.join(f'<path d="M{a*x} {a*y}L{b*x} {b*y}" stroke="#fff" stroke-width="{w}" stroke-linecap="round"/>' for x in (1, -1) for y in (1, -1))
def frame(w, r): return f'<rect x="{w/2}" y="{w/2}" width="{48-w}" height="{48-w}" rx="{r}" fill="none" stroke="#fff" stroke-width="{w}"/>'

# name: (view box, drawing, cell size, corner). A corner above 0, in view-box units, means that the sign is stretched like a frame.
SIGNS = {
    # the blacks: two long axes crossed under a crown, after Lord Dustin's arms. The greens: a tower with a fire on top, after Lord Hightower's. Both drawn by us
    'emblem_0': ('0 0 48 48', lines('<path d="M9 45 33 17M39 45 15 17"/>', 3.4) + '<path d="M29 15c1-6 5-10 11-11 5 5 6 12 3 18-3-3-5-4-7-3Z"/><path d="M19 15C18 9 14 5 8 4 3 9 2 16 5 22c3-3 5-4 7-3Z"/>', 128, 0),
    'emblem_0_light': ('0 0 48 48', '<path d="M17.500 4 21 8l3-6 3 6 3.500-4-1.500 9h-10Z"/>', 128, 0),
    'emblem_1': ('0 0 48 48', '<path d="M13 19v-6h5v3h3.500v-3h5v3H30v-3h5v6l-3 4 2 19H14l2-19Z"/><path d="M9 43h30v3H9Z"/>', 128, 0),
    'emblem_1_light': ('0 0 48 48', '<path d="M24 0c4 5 5 6.500 5 8.500a5 5 0 0 1-1 2.500h-8a5 5 0 0 1-1-2.500C19 6.500 20 5 24 0Z"/>', 128, 0),
    'flame': ('0 0 24 24', '<path d="M12 1c6 8 7.500 11 7.500 14.500a7.500 7.500 0 0 1-15 0C4.500 12 6 9 12 1Z"/>', 128, 0),
    'flame_core': ('0 0 24 24', '<path d="M12 11c2.500 3.500 3 4.700 3 6a3 3 0 0 1-6 0c0-1.300.500-2.500 3-6Z"/>', 128, 0),
    'blade': ('0 0 48 48', lines('<path d="M41 6 39 14 20 33l-5-5L34 9Z"/><path d="M10 25l13 13M14 34 6 42"/>'), 128, 0),
    'spear': ('0 0 48 48', lines('<path d="M6 42 32 16"/><path d="M30 18c0-6 4-10 12-12-2 8-6 12-12 12Z"/>'), 128, 0),
    'bow': ('0 0 48 48', lines('<path d="M10 5c20 0 33 13 33 33M10 5l8 14 11 11 14 8M7 41 38 10M38 10v8M38 10h-8M7 41v-7M7 41h7"/>'), 128, 0),
    'dragon': ('0 0 48 48', lines('<path d="M3 20c7-9 13-11 18-9l3 5 3-5c5-2 11 0 18 9-6-2-9-1-11 3-3-1-5 0-6 3l-4 16-4-16c-1-3-3-4-6-3-2-4-5-5-11-3Z"/>'), 128, 0),
    'pole': ('0 0 24 24', '<path d="M5 2v21" stroke="#fff" stroke-width="2.4"/>', 128, 0),
    'pennant': ('0 0 24 24', '<path d="M6 3h15l-4 5 4 5H6Z"/>', 128, 0),
    'pennant_empty': ('0 0 24 24', '<path d="M7 4h13l-4 4 4 4H7Z" fill="none" stroke="#fff" stroke-width="2"/>', 128, 0),
    'less': ('0 0 24 24', '<path d="M15 4 7 12l8 8" fill="none" stroke="#fff" stroke-width="3"/>', 128, 0),
    'more': ('0 0 24 24', '<path d="m9 4 8 8-8 8" fill="none" stroke="#fff" stroke-width="3"/>', 128, 0),
    'disc': ('0 0 64 64', '<circle cx="32" cy="32" r="32"/>', 128, 0),
    'ring': ('0 0 28 28', '<circle cx="14" cy="14" r="11" fill="none" stroke="#fff" stroke-width="3"/>', 128, 0),
    'earshot': ('0 0 100 100', '<circle cx="50" cy="50" r="48.5" fill="none" stroke="#fff" stroke-width="2.6"/>', 128, 0),
    'arrow': ('0 0 24 24', '<path d="M12 1 21 23 12 18 3 23Z"/>', 128, 0),
    'diamond': ('0 0 24 24', '<path d="M0 12 12 2 24 12 12 22Z"/>', 128, 0),
    'sight': ('0 0 80 80', lines('<path d="M10 24a34 34 0 0 1 60 0M10 56a34 34 0 0 0 60 0"/>', 3), 128, 0),
    'hit': ('-36 -36 72 72', cross(12, 26, 5), 128, 0),
    'kill': ('-40 -40 80 80', cross(12, 34, 8), 128, 0),
    'block': ('-66 -66 132 132', lines('<path d="M-46 30A56 56 0 0 0 46 30"/>', 5), 256, 0),
    'turned': ('-120 -120 240 240', lines('<path d="M-62 40A74 74 0 0 0 62 40"/>', 13) + lines('<path d="M0 92V112M-40 82l-9 18M40 82l9 18"/>', 7), 256, 0),
    'struck': ('-130 -130 260 260', lines('<path d="M10 -112a384 384 0 0 0 0 224"/>', 12), 256, 0),
    'panel': ('0 0 48 48', '<rect width="48" height="48" rx="4"/>', 96 + 16, 8),
    'panel_thin': ('0 0 48 48', frame(1.2, 4), 96 + 16, 8),
    'panel_edge': ('0 0 48 48', frame(2, 4), 96 + 16, 8),
    'panel_focus': ('0 0 48 48', frame(3, 4), 96 + 16, 8),
    'key': ('0 0 48 48', '<rect width="48" height="48" rx="6"/>', 96 + 16, 10),
    'key_edge': ('0 0 48 48', frame(2, 6), 96 + 16, 10),
}

def draw(box, body, cell):
    inner = cell - 2 * PAD
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" width="{inner}" height="{inner}" fill="#fff">{body}</svg>'
    big = Image.open(io.BytesIO(cairosvg.svg2png(svg.encode(), output_width=inner * 4, output_height=inner * 4))).getchannel('A')
    return np.asarray(big.resize((inner, inner), Image.BOX))

sheet = np.zeros((SIZE, SIZE), np.uint8); rows = []; x = y = tall = 0
def put(name, a, corner, full=False):
    global x, y, tall
    h, w = a.shape; cw, ch = w + 2 * PAD, h + 2 * PAD
    if x + cw > SIZE: x, y, tall = 0, y + tall, 0
    if corner or full: sheet[y:y+ch, x:x+cw] = np.pad(a, PAD, mode='edge')      # frames and fills run on past their edge, so that shrinking them does not fade them
    else: sheet[y+PAD:y+PAD+h, x+PAD:x+PAD+w] = a
    rows.append(f'{name},{x+PAD},{y+PAD},{w},{h},{corner * 2}'); x += cw; tall = max(tall, ch)

for name, (box, body, cell, corner) in sorted(SIGNS.items(), key=lambda s: -s[1][2]): put(name, draw(box, body, cell), corner)
# a soft dark cloud for behind words, and the darkened edge of the fallen screen
g = np.linspace(-1, 1, 240); r = np.hypot(*np.meshgrid(g, g)); put('cloud', (255 * np.clip(1 - r, 0, 1) ** 2 * (3 - 2 * np.clip(1 - r, 0, 1))).astype(np.uint8), 0)
r = r / 2 ** 0.5; put('edge', (255 * np.interp(r, [0, 0.45, 1], [0.42, 0.34, 0.86])).astype(np.uint8), 0, True)
assert y + tall <= SIZE, 'the sheet is full'
os.makedirs(OUT, exist_ok=True)
Image.merge('RGBA', [Image.new('L', (SIZE, SIZE), 255)] * 3 + [Image.fromarray(sheet)]).save(os.path.join(OUT, 'signs.png'))
open(os.path.join(OUT, 'signs.csv'), 'w', newline='\n').write('\n'.join(rows) + '\n'); print(len(rows), 'signs', y + tall, 'rows used')
