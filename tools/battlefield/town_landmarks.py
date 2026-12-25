"""The Bawdy Badger, the Bloody Caltrops and the stable by the South Gate.

  python town_landmarks.py OUTPUT_DIR [badger_house | caltrops_house | south_stable ...]

Needs numpy and scipy. Metres, Y up, ground at Y=0, origin at the middle of the footprint, street front at +Z.
Seeds are fixed, so the same command always writes the same files.

Only the two inn names are recorded. Every shape and material here is a proposal. The inn signs, flowers and
climbing roses are separate pieces, so both fronts leave room for them:
  roses   x 1.8 to 4.4, up to y 3.25, z 5.0 to 5.6
  herbs   x -4.4 to -1.6, z 5.0 to 6.0
  sign    in front of z 6.4
"""
import os
import sys
import numpy as np

from clutter import grid
from pieces import A, BACK, CLOTH, GLOW, GRASS, IRON, PLASTER, STONE, THATCH, WOOD, Piece, barrel, fbm3, heading, leaf, noise3, normals, turn, unit
from siege_town import CHEAP, ledge, quoins, weather
from tumbleton import STRAW, panel, thatch, tiled

UP, OUT, SIDE = A(0, 1, 0), A(0, 0, 1), A(1, 0, 0)
OAK = A(.62, .53, .45)          # structural oak, dark with age
SILVER = A(1.12, 1.06, .98)     # boards bleached by the weather
SOOT = A(.2, .19, .185)
LEATHER = A(.5, .235, .1)


# ---------------------------------------------------------------- shared joinery and masonry. Walls are drawn at z=0, facing +Z
def rect_wall(s, x0, x1, y0, y1, holes=(), thick=.5, size=(.5, 1.05), wear=.024):
    """Coursed stone with square openings (x0, x1, sill, head), each under its own lintel. Mortar behind stops light coming through the joints."""
    def lay(a, b, lo, hi):
        if b - a > .12 and hi - lo > .1: leaf(s, (a, 0), (b, 0), lo, hi, thick, (0, 1), size=size, wear=wear, **CHEAP); panel(s, (a, lo, -thick * .4), (b - a, 0, 0), (0, hi - lo, 0), A(.42, .38, .32), STONE, 0, 1.)
    at = x0
    for a, b, sill, head in sorted(holes):
        lay(at, a, y0, y1); lay(a, b, y0, sill); lay(a, b, head, y1); at = b
    lay(at, x1, y0, y1)


def strap_hinge(s, a, b, out, wide=.075):
    """Forged strap with studs, tapering to a point."""
    a, b, out = A(*a), A(*b), A(*out)
    s.bar([a, b], wide, .022, IRON, up=out, sides=6, tone=.42, rough=.002, taper=(1.25, .45))
    for t in (.14, .42, .7): stud(s, a + (b - a) * t + out * .01, out, .022)


def stud(s, at, out, r=.03):
    R = np.stack([unit(np.cross(A(*out), UP + .01 * SIDE)), A(*out), np.cross(unit(np.cross(A(*out), UP + .01 * SIDE)), A(*out))], 1)
    s.lathe([(r, 0), (r * .8, r * .6), (.001, r)], IRON, .55, 6, at, R)


def shutter(s, hinge, e, out, wide, high, angle, tone, slats=True):
    """A leaf hung at `hinge`, closing along e, swung `angle` open. Slatted, so the light behind shows through."""
    hinge, e, out = A(*hinge), A(*e), A(*out)
    q = e * np.cos(angle) + out * np.sin(angle); n = np.cross(q, UP)
    for t in (.04, wide - .04): s.bar([hinge + q * t, hinge + q * t + UP * high], .075, .045, up=n, sides=6, tone=tone, rough=.003)
    for y in (.045, high * .5, high - .045): s.bar([hinge + q * .02 + UP * y, hinge + q * (wide - .02) + UP * y], .085, .05, up=n, sides=6, tone=tone * .9, rough=.003)
    if slats:
        for y in np.arange(.13, high - .1, .088): s.bar([hinge + q * .06 + UP * y, hinge + q * (wide - .06) + UP * y], .062, .012, up=unit(n + UP * .9), sides=6, tone=tone * s.r.uniform(.8, 1.15), rough=.002)
    else:
        n_ = max(2, int(wide / .15))
        for t in (np.arange(n_) + .5) * wide / n_: s.bar([hinge + q * t, hinge + q * t + UP * high], wide / n_ - .006, .026, up=n, sides=6, tone=tone * s.r.uniform(.8, 1.15), rough=.003)
    for y in (.16, high - .16): strap_hinge(s, hinge + UP * y + n * .03, hinge + q * wide * .8 + UP * y + n * .03, n, .05)


def warm_wall(s, x0, x1, y0, y1, z, hot, dim=.62):
    """A lamplit wall. The light falls off from `hot` (x, y), so it never reads as one flat orange sheet."""
    panel(s, (x0, y0, z), (x1 - x0, 0, 0), (0, y1 - y0, 0), A(1, 1, 1), GLOW, 0, .11)
    P, N, U, C, F, k = s.parts[-1]
    d = np.hypot(P[:, 0] - hot[0], (P[:, 1] - hot[1]) * 1.2)
    glow = dim + (1.62 - dim) * np.exp(-(d / .8) ** 2) + .1 * fbm3(P * 3.1, 3, 5)
    s.parts[-1] = P, N, U, glow[:, None] * A(1.05, 1.0, .9), F, k


def public_room(s, x0, x1, y0, y1, deep):
    """What a passer-by sees of the public room: a lamplit wall, a shelf of jugs, a table and its tankards."""
    m = (x0 + x1) / 2; z = -deep
    warm_wall(s, x0, x1, y0, y1, z, (m + .35, y0 + .75))
    for o, u, v, tone in (((x0, y0, z), (0, 0, deep), (0, y1 - y0, 0), .75), ((x1, y0, z), (0, y1 - y0, 0), (0, 0, deep), .75), ((x0, y1, z), (0, 0, deep), (x1 - x0, 0, 0), .5), ((x0, y0, z), (x1 - x0, 0, 0), (0, 0, deep), .8)):
        panel(s, o, u, v, OAK * tone * 1.6, WOOD, 0, .5)
        P, N, U, C, F, k = s.parts[-1]
        if N[0] @ (A(m, (y0 + y1) / 2, z / 2) - P.mean(0)) < 0: s.parts[-1] = P, -N, U, C, F[:, ::-1], k
    for x in np.linspace(x0 + .3, x1 - .3, 4): s.bar([(x, y1 - .1, z), (x, y1 - .1, -.1)], .13, .17, sides=6, tone=.42)
    s.bar([(x0 + .1, y0 + .92, z + .13), (x1 - .1, y0 + .92, z + .13)], .24, .045, sides=6, tone=.5)
    for i, x in enumerate(np.arange(x0 + .3, x1 - .2, .235)):
        k = s.r.uniform(.75, 1.2)
        if i % 3 == 1: s.lathe(A([.001, 0], [.055, 0], [.062, .15], [.05, .16], [.001, .15]) * k, IRON, A(1.1, .85, .45), 12, (x, y0 + .945, z + .14))
        else: s.lathe(A([.001, 0], [.05, 0], [.083, .07], [.07, .14], [.032, .19], [.042, .22], [.001, .215]) * k, STONE, A(1.0, .52, .3) * s.r.uniform(.7, 1.2), 12, (x, y0 + .945, z + .14))
    s.bar([(x0 + .35, y0 + .2, -.62), (x1 - .35, y0 + .2, -.62)], .62, .07, sides=8, tone=.95)
    for x in (m - .62, m + .1, m + .52): s.lathe([(.001, 0), (.052, 0), (.058, .13), (.046, .135), (.04, .02), (.001, .02)], WOOD, 1.1, 12, (x, y0 + .235, -.58 + .1 * np.sin(x * 9)))
    x = m - .22; s.lathe([(.001, 0), (.07, .004), (.02, .02), (.02, .14), (.001, .14)], IRON, .8, 10, (x, y0 + .235, -.6)); s.lathe([(.001, 0), (.016, .02), (.001, .07)], GLOW, A(2, 1.8, 1.4), 8, (x, y0 + .375, -.6))


def pane(s, x0, x1, y0, y1, z, lit=True, lead=.17):
    """Small leaded panes, brightest low down where the lamp stands. Unlit ones are near black."""
    panel(s, (x0, y0, z), (x1 - x0, 0, 0), (0, y1 - y0, 0), A(.05, .055, .065), GLOW if lit else IRON, 0, .12)
    if lit:
        P, N, U, C, F, k = s.parts[-1]; d = np.hypot(P[:, 0] - x0 * .4 - x1 * .6, (P[:, 1] - y0 - (y1 - y0) * .3) * .8) / max(x1 - x0, .6 * (y1 - y0))
        s.parts[-1] = P, N, U, (.5 + .75 * np.exp(-(d / .55) ** 2))[:, None] * A(1.05, .98, .85), F, k
    w, h = x1 - x0, y1 - y0
    for sg in (-1, 1):      # diamond lattice, cut to the frame
        for c in np.arange(-h, w + h, lead * 1.5):
            p = [(x, y) for x, y in ((c, 0), (c + sg * h * .75, h))]; ends = []
            for t in np.linspace(0, 1, 41):
                x = p[0][0] + (p[1][0] - p[0][0]) * t
                if 0 <= x <= w: ends.append((x, h * t))
            if len(ends) > 4: s.bar([(x0 + ends[0][0], y0 + ends[0][1], z + .015), (x0 + ends[-1][0], y0 + ends[-1][1], z + .015)], .014, .012, IRON, up=OUT, sides=4, tone=.22, rough=0, seg=3.)


def backing(s, x0, x1, y0, y1, z, holes=()):
    """A dark sheet between two skins of boards, so that no daylight shows between them."""
    at = x0
    for a, b, lo, hi in sorted(holes) + [(x1, x1, y1, y1)]:
        for p, q, c, d in ((at, a, y0, y1), (a, b, y0, lo), (a, b, hi, y1)):
            if q - p > .01 and d - c > .01:
                for turned in (False, True): panel(s, (q if turned else p, c, z), (p - q if turned else q - p, 0, 0), (0, d - c, 0), SOOT, WOOD, 0, 2.)
        at = b


def wall_lantern(s, at, reach=.42):
    """An iron bracket and a caged lamp, off a wall that faces +Z."""
    x, y, z = at
    s.bar([(x, y + .48, z - .03), (x, y - .1, z - .03)], .07, .025, IRON, up=OUT, sides=6, tone=.42)
    s.bar([(x, y + .42, z), (x, y + .42, z + reach + .06)], .032, .032, IRON, sides=6, tone=.42, rough=.002)
    s.bar([(x, y, z), (x, y + .1, z + reach * .55), (x, y + .4, z + reach * .85)], .026, .026, IRON, up=SIDE, sides=6, tone=.42, rough=.002, seg=.08)
    s.bar([(x, y + .41, z + reach), (x, y + .27, z + reach)], .015, .015, IRON, up=SIDE, sides=5, tone=.42, rough=0)
    lamp(s, (x, y - .12, z + reach))


def lamp(s, at, k=1.):
    at = A(*at)
    s.lathe(A([.001, 0], [.1, 0], [.1, .03], [.085, .035]) * k, IRON, .5, 8, at); s.lathe(A([.078, .035], [.088, .25]) * k, GLOW, A(1.75, 1.45, 1.1), 8, at)
    s.lathe(A([.12, .245], [.115, .265], [.04, .34], [.03, .38], [.001, .39]) * k, IRON, .5, 8, at)
    for a in np.arange(4) * np.pi / 2 + .4: d = A(np.cos(a), 0, np.sin(a)); s.bar([at + (d * .092 + UP * .03) * k, at + (d * .1 + UP * .25) * k], .014 * k, .014 * k, IRON, up=d, sides=5, tone=.45, rough=0)


def boards(s, x0, x1, bottom, top, z, tone, wide=.215, holes=(), paint=None, deep=.034):
    """Upright weatherboards, each its own shade. top is a height or a function of x; holes are (x0, x1, sill, head)."""
    n = max(1, int(round((x1 - x0) / wide))); w = (x1 - x0) / n
    for i in range(n):
        x = x0 + (i + .5) * w; hi = top(x) if callable(top) else top; cuts = [(bottom, hi)]
        for a, b, lo, up in holes:
            if a - w * .45 < x < b + w * .45: cuts = [(p, q) for c, d in cuts for p, q in ((c, min(d, lo)), (max(c, up), d)) if q - p > .06]
        c = (tone if paint is None else paint(x)) * s.r.uniform(.68, 1.2) * A(1, s.r.uniform(.97, 1.03), s.r.uniform(.93, 1.05))
        for lo, hi in cuts: s.bar([(x, lo, z + s.r.normal(0, .005)), (x + s.r.normal(0, .004), hi, z)], w - .008, deep, up=OUT, sides=6, tone=c, rough=.005, seg=.5)


def gable_boards(s, half, y, rise, z, tone, paint=None, holes=(), truss=True):
    """A boarded gable with its rafters, collar and king post showing."""
    line = lambda x: y + rise * (1 - abs(x) / half)
    P = A([-half, y, z - .05], [half, y, z - .05], [0, y + rise, z - .05]); s.add(P, P[:, :2], np.array([[0, 1, 2]]), WOOD, SOOT)
    boards(s, -half + .12, half - .12, y, lambda x: line(x) - .02, z, tone, holes=holes, paint=paint)
    if not truss: return
    for q in (-1, 1): s.bar([(q * half, y, z + .08), (0, y + rise, z + .08)], .24, .16, up=OUT, sides=16, tone=OAK)
    c = y + rise * .42; w = half * .58; s.bar([(-w, c, z + .07), (w, c, z + .07)], .2, .14, up=OUT, sides=16, tone=OAK)
    s.bar([(0, c, z + .06), (0, y + rise - .05, z + .06)], .19, .13, up=OUT, sides=16, tone=OAK)


def caltrop(s, at, r, tone=.62):
    """Four iron points, one always up: the inn's name, forged into its roofline."""
    at = A(*at)
    for d in (A(0, 1, 0), A(0, -1 / 3, .943), A(.816, -1 / 3, -.471), A(-.816, -1 / 3, -.471)):
        s.bar([at - d * r * .1, at + d * r], r * .24, r * .24, IRON, up=A(.31, .2, .93), sides=6, square=2, tone=tone, taper=(1, .05), rough=.001, seg=r / 3)


def wall_anchor(s, x, y, r=.34):
    """The iron tie plate that holds a floor beam to the wall, forged as a caltrop seen flat on."""
    for a in (np.pi / 2, np.pi * 7 / 6, np.pi * 11 / 6): d = A(np.cos(a), np.sin(a), 0); s.bar([(x, y, .06), A(x, y, .06) + d * r], .085, .045, IRON, up=OUT, sides=6, tone=.42, taper=(1.2, .3), rough=.002)
    stud(s, (x, y, .075), OUT, .065)


def stack(s, x, z, y0, y1, half, tone, pots=2):
    """A chimney laid in brick-high courses, corbelled at the head."""
    y, k = y0, 0; w, d = half; s.block((x, (y0 + y1) / 2, z), (w - .05, (y1 - y0) / 2, d - .05), tone=tone * .55, wear=.004)
    while y < y1:
        g = .05 if y > y1 - .5 else 0; cut = s.r.uniform(-.25, .25)
        for q in (-1, 1):      # two stones to a course, their joint turned at each one
            if k % 2: c = (w + g + q * cut * w) / 2; s.block((x - q * (w + g - c), y + .115, z), (c - .004, .112, d + g), wear=.012, fine=4, tone=tone * s.r.uniform(.8, 1.2))
            else: c = (d + g + q * cut * d) / 2; s.block((x, y + .115, z - q * (d + g - c)), (w + g, .112, c - .004), wear=.012, fine=4, tone=tone * s.r.uniform(.8, 1.2))
        y += .23; k += 1
    s.block((x, y + .05, z), (w + .12, .06, d + .12), wear=.02, tone=tone * 1.1)
    for i in range(pots): s.lathe([(.12, 0), (.15, .1), (.11, .42), (.14, .47), (.1, .48), (.08, .06)], STONE, A(.95, .47, .3), 14, (x + (i - (pots - 1) / 2) * w * 1.05, y + .1, z))


def tint(s, slot, dye, first=0):
    for i in range(first, len(s.parts)):
        P, N, U, C, F, k = s.parts[i]
        if k == slot: s.parts[i] = P, N, U, C * dye, F, k


# ---------------------------------------------------------------- the Bawdy Badger: low, broad, timber and thatch
B_FLOOR, B_EAVES, B_RISE, B_HALF = 3.35, 5.9, 3.7, 5.35
BLAZE = lambda half: lambda x: A(1.5, 1.42, 1.22) if abs(x) < half * .17 or abs(x) > half * .56 else A(.2, .185, .18)      # a badger's face in painted boards


def badger_ground(seed, face):
    s = Piece(seed); r = s.r; front = face == 0
    if front: rooms, gaps = [(-4.15, -1.75, 1.12, 2.55)], [(-.92, .92, -.9, 2.42)]
    elif face == 2: rooms, gaps = [], [(-3.1, -2.2, 1.35, 2.3), (2.2, 3.1, 1.35, 2.3)]
    else: rooms, gaps = [(-1.2, 1.2, 1.2, 2.5)], [(-3.8, -3., 1.35, 2.3), (3., 3.8, 1.35, 2.3)]
    rect_wall(s, -5, 5, -.9, B_FLOOR, rooms + gaps, size=(.32, .78), wear=.034)
    for a, b, sill, head in rooms:
        public_room(s, a, b, sill, head, 1.12)
        s.bar([(a - .3, head + .1, -.02), (b + .3, head + .1, -.02)], .27, .34, up=OUT, sides=16, tone=OAK, rough=.02)
        s.block(((a + b) / 2, sill - .05, .03), ((b - a) / 2 + .14, .07, .23), wear=.03, tone=1.1)
        for x in (a + .04, (a + b) / 2, b - .04): s.bar([(x, sill, -.12), (x, head, -.12)], .1, .12, up=OUT, sides=6, tone=OAK)
        w = (b - a) / 2 - .06
        for q, x in ((1, a), (-1, b)): shutter(s, (x, sill + .02, .06), (q, 0, 0), OUT, w * .72, head - sill - .05, r.uniform(.98, 1.12), A(.72, .5, .33))
    for a, b, sill, head in gaps:
        if sill < 0: continue
        pane(s, a, b, sill, head, -.17, face != 2 and a < 0)
        s.bar([(a - .18, head + .07, 0), (b + .18, head + .07, 0)], .2, .3, up=OUT, sides=16, tone=OAK); s.block(((a + b) / 2, sill - .04, .02), ((b - a) / 2 + .1, .06, .2), wear=.03)
        for q, x in ((1, a), (-1, b)): shutter(s, (x, sill + .02, .05), (q, 0, 0), OUT, (b - a) / 2 - .02, head - sill - .04, r.uniform(.2, 2.3), A(.72, .5, .33))
    if front: badger_door(s)
    # joists of the wide upper floor, riding over the wall, with knees where nothing grows below
    for x in np.arange(-4.9, 4.95, .7): s.bar([(x, B_FLOOR + .1, -.45), (x, B_FLOOR + .1, .4)], .17, .2, sides=6, tone=OAK * r.uniform(.8, 1.15))
    for x in (-4.72, -1.36, 1.36, 4.72): s.bar([(x, 2.46, .03), (x, 2.86, .1), (x, B_FLOOR + .02, .33)], .17, .19, up=SIDE, sides=16, tone=OAK, seg=.12); s.block((x, 2.44, .03), (.13, .1, .14), wear=.02, tone=1.05)
    return s


def badger_door(s):
    """Low and wide, black oak, one leaf's hatch open on the light. The step is dished by three hundred years of boots."""
    r = s.r
    for x in (-.92, .92): s.bar([(x, -.1, -.14), (x, 2.44, -.14)], .22, .34, up=OUT, sides=16, tone=OAK, rough=.012)
    s.bar([(-1.35, 2.56, -.02), (0, 2.63, -.02), (1.35, 2.56, -.02)], .32, .4, up=OUT, sides=16, tone=OAK * 1.1, rough=.02)
    hatch = (.2, .64, 1.32, 1.8)
    boards(s, -.81, .81, .03, 2.42, -.2, A(.62, .43, .3), .2, [hatch], deep=.07)
    warm_wall(s, .16, .86, 1.2, 1.9, -.3, (.5, 1.35), .5)
    for y in (1.31, 1.81): s.bar([(.19, y, -.18), (.82, y, -.18)], .06, .06, up=OUT, sides=6, tone=.6)
    for x in (.32, .44, .56, .68): s.bar([(x, 1.3, -.19), (x, 1.82, -.19)], .02, .02, IRON, up=OUT, sides=5, tone=.4)
    for y in (.4, 2.08):
        for q in (-1, 1): strap_hinge(s, (q * .8, y, -.155), (q * .1, y, -.155), OUT, .09)
    s.bar([(0, .05, -.15), (0, 2.4, -.15)], .05, .03, up=OUT, sides=6, tone=.5)
    a = np.linspace(0, 2 * np.pi, 15); s.bar(np.stack([-.16 + .075 * np.cos(a), 1.06 + .075 * np.sin(a), a * 0 - .13], 1), .02, .02, IRON, up=OUT, sides=6, seg=.03, rough=0, tone=.9)
    s.block((0, -.1, .1), (1.16, .19, .42), wear=.02, fine=11, tone=1.2)
    P, N, U, C, F, k = s.parts[-1]; hollow = np.exp(-(P[:, 0] / .52) ** 2) * (P[:, 1] > -.05); P = P - UP * (hollow * .075)[:, None]
    s.parts[-1] = P, normals(P, F), U, C * (1 + .22 * hollow)[:, None], F, k
    for x in (-1.36, 1.36): wall_lantern(s, (x, 1.98, .03), .3)


def badger_upper(seed, face):
    """Weatherboards between heavy posts, under a shadowed row of shutters."""
    s = Piece(seed); r = s.r; h = B_HALF; y0, y1 = B_FLOOR + .2, B_EAVES; front = face == 0
    panel(s, (-h, y0, -.09), (2 * h, 0, 0), (0, y1 - y0, 0), SOOT, WOOD, 0, 1.2)
    bays = np.linspace(-h, h, 7); mids = (bays[1:] + bays[:-1]) / 2; pick = (0, 1, 4, 5) if front else (1, 4) if face != 2 else (0, 3)
    holes = [(mids[i] - .44, mids[i] + .44, y0 + .62, y0 + 1.62) for i in pick]
    boards(s, -h + .1, h - .1, y0 + .08, y1 - .05, 0, SILVER, holes=holes)
    for x in bays: s.bar([(x, y0, .05), (x, y1, .05)], .25, .2, up=OUT, sides=16, tone=OAK * r.uniform(.85, 1.15), rough=.014)
    for y, w in ((y0 + .02, .34), (y1 - .08, .28)): s.bar([(-h - .1, y, .06), (h + .1, y, .06)], w, .26, up=OUT, sides=16, tone=OAK, rough=.016)
    s.bar([(-h, y0 + .5, .05), (h, y0 + .5, .05)], .15, .13, up=OUT, sides=16, tone=OAK)
    for i in {0, 1, 2, 3, 4, 5} - set(pick):
        a, b = bays[i] + .1, bays[i + 1] - .1; q = 1 if i < 3 else -1
        s.bar([(a if q > 0 else b, y0 + .6, .05), ((a + b) / 2, y0 + 1.42, .05), (b if q > 0 else a, y1 - .2, .05)], .18, .12, up=OUT, sides=16, tone=OAK)
    for n, (a, b, sill, head) in enumerate(holes):
        lit = front and n in (1, 2) or not front and n == 0
        pane(s, a, b, sill, head, -.07, lit)
        for y in (sill - .03, head + .03): s.bar([(a - .1, y, .06), (b + .1, y, .06)], .1, .2, up=OUT, sides=6, tone=OAK)
        s.bar([((a + b) / 2, sill, -.02), ((a + b) / 2, head, -.02)], .045, .05, up=OUT, sides=6, tone=OAK)
        for q, x in ((1, a), (-1, b)): shutter(s, (x, sill, .1), (q, 0, 0), OUT, .43, head - sill, r.uniform(2.2, 2.8) if r.random() < .6 else r.uniform(.5, 1.2), A(.72, .5, .33))
    return s


def badger_house():
    s = Piece(811); e = B_HALF
    s.block((0, 1.1, 0), (3.7, 2.1, 3.7), tone=.3)
    for face in range(4):
        R = heading(face * np.pi / 2); s.join(badger_ground(812 + face, face), R, R @ A(0, 0, 5)); s.join(badger_upper(822 + face, face), R, R @ A(0, 0, e))
    for x in (-1, 1):
        for z in (-1, 1): quoins(s, x * 5, z * 5, -.9, B_FLOOR, (x, z), .4, .42, .25, .04)
    P = A([-e, 3.44, -e], [e, 3.44, -e], [e, 3.44, e], [-e, 3.44, e]); s.add(P, P[:, [0, 2]], np.array([[0, 1, 2], [0, 2, 3]]), WOOD, OAK * .7)      # soffit
    roof = Piece(833); thatch(roof, 2 * e, e, B_EAVES + .04, B_RISE, over=.88)
    s.join(roof, heading(np.pi / 2))
    for q in (-1, 1): g = Piece(835 + q); gable_boards(g, e - .05, B_EAVES, B_RISE - .05, 0, SILVER, holes=[(-.95, -.35, B_EAVES + .55, B_EAVES + 1.25)]); pane(g, -.98, -.32, B_EAVES + .52, B_EAVES + 1.28, -.03); s.join(g, heading(q * np.pi / 2), (q * (e - .02), 0, 0))
    # the dormer over the door: a striped gable that says badger with no sign in sight
    w, y, z, rise = 1.42, 6.72, 5.62, 1.62; d = Piece(841); thatch(d, 3.2, w, y + .02, rise, over=.36); s.join(d, at=(0, 0, z - 1.6))
    g = Piece(842); P = A([-w, 5.6, -.05], [w, 5.6, -.05], [w, y, -.05], [0, y + rise, -.05], [-w, y, -.05]); g.add(P, P[:, :2], np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4]]), WOOD, SOOT)
    boards(g, -w + .02, w - .02, 5.9, lambda x: y + (rise - .06) * (1 - abs(x) / w), 0, SILVER, .19, paint=BLAZE(w))
    for q in (-1, 1): g.bar([(q * w, 5.8, .02), (q * w, y + .05, .02)], .17, .17, up=OUT, sides=16, tone=OAK); g.bar([(q * (w + .02), y - .03, .07), (0, y + rise, .07)], .16, .12, up=OUT, sides=16, tone=OAK)
    g.bar([(-w - .08, 6.02, .06), (w + .08, 6.02, .06)], .2, .16, up=OUT, sides=16, tone=OAK); s.join(g, at=(0, 0, z))
    for q in (-1, 1): panel(s, (q * w, 5.6, z - 3) if q > 0 else (q * w, 5.6, z), (0, 0, 3 * q), (0, 1.35, 0), SILVER * .7, WOOD, 0, .6); P, N, U, C, F, k = s.parts[-1]; s.parts[-1] = (P, N, U, C, F, k) if N[0, 0] * q > 0 else (P, -N, U, C, F[:, ::-1], k)
    stack(s, -2.9, -1.5, 7.4, 10.75, (.72, .5), A(.86, .72, .6), 2)
    return weather(s, 0, 1.5)


# ---------------------------------------------------------------- the Bloody Caltrops: tall, grey, stepped and spiked
C_FOOT, C_MID, C_EAVES, C_STEPS, C_RUN, C_TREAD = -1.4, 3.55, 7.6, 7, .72, .66
C_DOOR = 1.18      # half the clear width of the arch
COLD = A(.66, .7, .78)
BLOOD = A(.72, .11, .075)


def iron_cage(s, x, sill, w, high):
    """A window grille that stands off the wall, with its bars turned out into points."""
    for q in np.linspace(-w, w, 5): s.bar([(x + q, sill + .02, .13), (x + q, sill + high + .1, .13)], .03, .03, IRON, up=OUT, sides=5, tone=.4, rough=.001, seg=.5)
    for y in np.linspace(sill + .14, sill + high - .1, 4): s.bar([(x - w - .1, y, .13), (x + w + .1, y, .13)], .045, .024, IRON, up=OUT, sides=5, tone=.4, rough=.001, seg=.5); [s.bar([(x + q * (w + .09), y, -.05), (x + q * (w + .09), y, .14)], .03, .03, IRON, sides=5, tone=.4, rough=0) for q in (-1, 1)]
    for q in np.linspace(-w, w, 5): s.bar([(x + q, sill + high + .08, .13), (x + q, sill + high + .24, .13)], .055, .03, IRON, up=OUT, sides=5, tone=.45, taper=(1, .05), rough=0)


def jambs(s, x, sill, w, high):
    """Dressed stones up both sides of an opening, long and short by turns."""
    n = max(2, round(high / .32)); h = high / n
    for q in (-1, 1):
        for k in range(n): l = .15 if (k + (q > 0)) % 2 else .22; s.block((x + q * (w + l), sill + h * (k + .5), -.17), (l, h / 2 - .005, .21), wear=.014, fine=4, tone=s.r.uniform(.95, 1.25))


def caltrops_face(seed, face):
    s = Piece(seed); front, gabled = face == 0, face in (0, 2); low, high = [], [(x, 4.55, .42, 1.95) for x in (-2.95, 0, 2.95)]
    low = [(-3., 1.3, .46, 1.65)] if front else [(x, 1.6, .34, 1.35) for x in (-2.9, 0, 2.9)]
    leaf(s, (-5, 0), (5, 0), C_FOOT, C_MID, .5, (0, 1), None, [(x + 5, y, w, t) for x, y, w, t in low] + ([(5, -.02, C_DOOR, 3.2)] if front else []), size=(.6, 1.25), wear=.034, **CHEAP)
    leaf(s, (-5, 0), (5, 0), C_MID, C_EAVES, .5, (0, 1), None, [(x + 5, y, w, t) for x, y, w, t in high], size=(.5, 1.05), wear=.024, **CHEAP)
    ledge(s, (-5, 0), (5, 0), C_MID - .12, (0, 1), .12, .22); gabled and ledge(s, (-5, 0), (5, 0), C_EAVES - .26, (0, 1), .14, .24)
    for n, (x, y, w, t) in enumerate(low + high):
        lit = front and n in (0, 2) or not front and n == 1
        pane(s, x - w - .02, x + w + .02, y - .02, y + t + .03, -.34, lit); s.block((x, y - .06, .05), (w + .16, .085, .24), wear=.02, tone=1.15); iron_cage(s, x, y, w, t - w * .6); jambs(s, x, y, w, t - w)
    for x in (-1.5, 1.5) if gabled else (-4.1, -1.5, 1.5, 4.1): wall_anchor(s, x, C_MID + .42)
    if not gabled:
        for x in np.arange(-4.6, 4.7, .92): s.block((x, C_EAVES - .42, .1), (.13, .17, .17), wear=.02)
    else: stepped_gable(s, front)
    if front: caltrops_door(s)
    return s


def stepped_gable(s, front):
    """Crow steps, capped in dressed stone, with iron caltrops standing on the shoulders and the crown."""
    slit = [(0, 8.75, .2, 1.7), (-1.7, 8.45, .2, 1.1), (1.7, 8.45, .2, 1.1)]
    for k in range(C_STEPS):
        h, y = 5 - C_RUN * k, C_EAVES + C_TREAD * k; holes = [(x + h, sill, w, t) for x, sill, w, t in slit if abs(x) < h - .3]
        leaf(s, (-h, 0), (h, 0), y, y + C_TREAD, .5, (0, 1), None, holes, size=(.45, .95), wear=.024, **CHEAP); leaf(s, (h, -.72), (-h, -.72), y, y + C_TREAD, .3, (0, -1), size=(.5, 1.), wear=.024, **CHEAP)
        for q in (-1, 1): s.block((q * (h - .2), y + C_TREAD / 2, -.36), (.23, C_TREAD / 2 - .01, .39), wear=.03, tone=1.1); s.block((q * (h - C_RUN / 2 - .02), y + C_TREAD + .07, -.36), (C_RUN / 2 + .1, .085, .5), wear=.025, tone=1.25)
    s.block((0, C_EAVES + C_TREAD * C_STEPS + .07, -.36), (.78, .1, .52), wear=.025, tone=1.25)
    for x, sill, w, t in slit: pane(s, x - .21, x + .21, sill, sill + t, -.3, front and x == 0); jambs(s, x, sill, .2, t); s.block((x, sill + t + .1, .02), (.4, .13, .28), wear=.02, tone=1.15); s.block((x, sill - .06, .04), (.34, .07, .26), wear=.02, tone=1.15)
    top = C_EAVES + C_TREAD * C_STEPS + .15
    s.bar([(0, top - .1, -.36), (0, top + .75, -.36)], .07, .07, IRON, up=OUT, sides=6, tone=.5); caltrop(s, (0, top + .92, -.36), .5)
    for q in (-1, 1): y = C_EAVES + C_TREAD + .14; s.bar([(q * 4.65, y, -.36), (q * 4.65, y + .3, -.36)], .055, .055, IRON, up=OUT, sides=6, tone=.5); caltrop(s, (q * 4.65, y + .4, -.36), .3)
    if front: wall_anchor(s, -2.9, C_EAVES + .55, .3); wall_anchor(s, 2.9, C_EAVES + .55, .3)


def caltrops_door(s):
    """A vaulted porch cut 1.3 m into the wall. The door hangs at its back, red, strapped and studded; the steps continue below Y=0 for ground that falls away."""
    r = s.r; w = C_DOOR + .02; deep = 1.34; spring = 2.02
    for q in (-1, 1):
        a, b = ((q * w, -deep - .1), (q * w, -.08)); leaf(s, a if q < 0 else b, b if q < 0 else a, 0, spring, .3, (-q, 0), size=(.4, .7), wear=.016, **CHEAP)
    g = np.linspace(0, np.pi, 19); zz = np.linspace(-deep - .1, -.35, 6); G, Z = np.meshgrid(g, zz, indexing='ij'); P = np.stack([w * np.cos(G), spring + w * np.sin(G), Z], 2).reshape(-1, 3); F = grid(19, 6); n = np.cross(P[F[0, 1]] - P[F[0, 0]], P[F[0, 2]] - P[F[0, 0]]); F = F if n @ (A(0, spring, 0) - P[0]) > 0 else F[:, ::-1]
    s.add(P, np.stack([(G * w).ravel(), Z.ravel()], 1), F, STONE, .8)
    for x in np.linspace(-w + .3, w - .3, 4):
        for z in (-1.12, -.68, -.24): s.block((x, -.065, z), (.29, .095, .21), wear=.012, fine=4, tone=r.uniform(.9, 1.2))
    panel(s, (-w, .006, -.3), (2 * w, 0, 0), (0, 0, -deep + .2), A(.4, .36, .3), STONE, 0, .6)
    z = -deep
    for i in range(12):
        x = (i - 5.5) * w / 6; top = spring + np.sqrt(max(.02, w * w - (abs(x) + w / 12) ** 2)); s.bar([(x, .02, z), (x, top, z)], w / 6 - .006, .09, up=OUT, sides=6, tone=BLOOD * r.uniform(.72, 1.2) * 1.5, rough=.004)
    for q in (-1, 1):
        for y in (.42, 1.2, 1.98): strap_hinge(s, (q * w * .97, y, z + .06), (q * .12, y, z + .06), OUT, .11)
        for y in (.15, .8, 1.6, 2.35):
            for x in (.22, .5, .8): stud(s, (q * x, y, z + .05), OUT, .034)
        a = np.linspace(0, 2 * np.pi, 17); s.bar(np.stack([q * .2 + .1 * np.cos(a), 1.02 + .1 * np.sin(a), a * 0 + z + .09], 1), .026, .026, IRON, up=OUT, sides=6, seg=.04, rough=0, tone=.8)
    # a fan of spikes fills the head of the arch, all above 2.34 m
    f = -.22; bar = 2.38; half = np.sqrt((w + .05) ** 2 - (bar - spring) ** 2); s.bar([(-half, bar, f), (half, bar, f)], .075, .05, IRON, up=OUT, sides=6, tone=.42)
    for x in np.linspace(-.9, .9, 9): s.bar([(x, bar, f), (x, spring + np.sqrt(w * w - x * x) + .04, f)], .034, .034, IRON, up=OUT, sides=5, tone=.42, rough=0)
    for x in np.linspace(-.9, .9, 9): s.bar([(x, bar + .28, f + .03), (x, bar + .4, f + .03)], .09, .02, IRON, up=OUT, sides=5, tone=.5, taper=(1, .05), rough=0)
    s.bar([(0, spring + w, -.8), (0, 2.78, -.8)], .015, .015, IRON, up=OUT, sides=5, tone=.4, rough=0); lamp(s, (0, 2.4, -.8))
    for x in (-1.86, 1.86): wall_lantern(s, (x, 2.62, .04), .4)
    # the lot falls 0.6 m from the middle of the house to its front, so the flight is built down below Y=0
    for k in range(6): s.block((0, -.17 * k - .175, .03 + .3 * k + .12), (1.5, .2, .24), wear=.02, fine=7, tone=r.uniform(1., 1.2))


def caltrops_house():
    s = Piece(851)
    s.block((0, 3.1, -.6), (4.42, 4.45, 3.9), tone=.3); s.block((0, 5.7, 3.6), (4.42, 1.8, .85), tone=.3)
    for q in (-1, 1): s.block((q * 3.05, 1.5, 3.8), (1.38, 2.6, .68), tone=.3)
    for face in range(4): R = heading(face * np.pi / 2); s.join(caltrops_face(852 + face, face), R, R @ A(0, 0, 5))
    for x in (-1, 1):
        for z in (-1, 1): quoins(s, x * 5, z * 5, C_FOOT, C_EAVES, (x, z), .5, .6, .32, .05)
    tint(s, STONE, COLD); mark = len(s.parts)
    roof = Piece(861); tiled(roof, 7.9, 5., C_EAVES, 4.2, A(.25, .28, .35), .32, .006); s.join(roof)
    for x, z in ((-1.7, -2.4), (1.7, -.6)): stack(s, x, z, 9.6, 13.3, (.42, .5), A(.5, .5, .54), 1)
    return weather(s, 0, 1.9)


# ---------------------------------------------------------------- the stable: open-fronted, boarded, hay in the loft
S_X, S_BACK, S_FRONT, S_EAVES, S_RISE = 5.3, -5.4, 4.7, 3.25, 3.5
AISLE = 2.1                              # centre line of the inner posts: the clear way between them is 3.9 m
S_BAYS = (-5.2, -2.45, .5, 2.75)         # three partitions make two stalls and a loose box each side; the last bay holds tack or fodder
# What a walker must not enter, as (name, x0, x1, z0, z1) in metres. All else inside the 12 x 12 m lot is open.
SOLID = [
    ('back wall', -5.6, 5.6, -5.75, -5.1), ('left wall', -5.75, -5.0, -5.75, 5.05), ('right wall', 5.0, 5.75, -5.75, 5.05),
    ('front wall, left', -5.75, -1.93, 4.35, 5.05), ('front wall, right', 1.93, 5.75, 4.35, 5.05),
    ('stalls, left', -5.4, -1.93, -5.4, 2.95), ('stalls, right', 1.93, 5.4, -5.4, 2.95),
    ('tack', -5.4, -3.3, 2.6, 4.7), ('fodder', 3.0, 5.4, 2.6, 4.7), ('tack post', -2.3, -1.93, 2.5, 3.0), ('ladder', 1.93, 3.05, 2.6, 3.6),
    ('tie rail, left', -5.55, -2.45, 5.5, 5.92), ('tie rail, right', 2.45, 5.55, 5.1, 5.95)]
S_OPEN = dict(x=(-1.93, 1.93), z=(-5.05, 6.0), height=3.0)


def hay_heap(s, at, half, high, strands=500, seed=0):
    """A mound of loose hay: a lumpy skin with stalks standing out of it."""
    r = s.r; n = 34; u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing='ij'); k = np.clip(1 - np.abs(u) ** 3.2, 0, 1) * np.clip(1 - np.abs(v) ** 3.2, 0, 1); q = np.stack([u * half[0] * 2.3, v * half[1] * 2.3, u * 0 + seed], 2)
    y = high * k ** .6 * (.86 + .3 * fbm3(q, 3, seed)) + .05 * noise3(q * 6) * k; P = np.stack([u * half[0], y, v * half[1]], 2).reshape(-1, 3) + A(*at); F = grid(n, n); F = F if np.cross(P[F[600, 1]] - P[F[600, 0]], P[F[600, 2]] - P[F[600, 0]])[1] > 0 else F[:, ::-1]
    s.add(P, P[:, [0, 2]] * .8, F, THATCH, A(1.25, 1.02, .6) * (.8 + .35 * fbm3(q.reshape(-1, 3) * 3, 3))[:, None]); N = normals(P, F); i = r.choice(np.flatnonzero(k.ravel() > .25), strands); straws(s, P[i] + N[i] * .01, N[i] * .55)


def straws(s, p, lean, long=(.1, .3)):
    r = s.r; n = len(p); g = r.random(n) * 6.2832; l = r.uniform(*long, (n, 1)); e = (np.stack([np.cos(g), 0 * g, np.sin(g)], 1) + lean) * l; w = np.stack([-np.sin(g), 0 * g, np.cos(g)], 1) * .004; X = np.stack([p - w, p + e - w, p + e + w, p + w], 1).reshape(-1, 3); k = np.arange(n)[:, None] * 4
    s.add(X, np.zeros((len(X), 2)), np.r_[k + [[0, 1, 2]], k + [[0, 2, 3]], k + [[0, 2, 1]], k + [[0, 3, 2]]], GRASS, np.repeat(np.asarray(STRAW)[r.integers(3, size=n)] * r.uniform(.8, 1.5, (n, 1)), 4, 0), N=np.tile(UP, (len(X), 1)))


def bedding(s, x0, x1, z0, z1, count, y=.03):
    r = s.r; p = np.stack([r.uniform(x0, x1, count), y + .035 * r.random(count), r.uniform(z0, z1, count)], 1); straws(s, p, r.normal(0, .03, (count, 3)) * A(0, 1, 0))


def saddle(s, at, R, dye):
    """A high-backed riding saddle over a woollen cloth, with its girth and stirrups."""
    o = Piece(int(abs(at[1]) * 100) + 7)
    for lift, long, spread, slot, tone in ((0, .36, 1.95, CLOTH, dye), (.03, .27, 1.55, CLOTH, LEATHER)):
        n, m = 23, 15; u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); a = np.clip(np.abs(u) * spread, 0, 1.45); drop = np.maximum(np.abs(u) * spread - 1.45, 0) * .34 + np.maximum(np.abs(u) - .55, 0) * .42
        rise = (np.clip(v - .45, 0, 1) ** 1.4 * .42 + np.clip(-v - .5, 0, 1) ** 1.4 * .5) * np.cos(a) ** 2 * (lift > 0); P = np.stack([v * long * (1 - .18 * u * u), (.2 + lift) * np.cos(a) - drop + rise, np.sign(u) * np.sin(a) * (.21 + lift)], 2).reshape(-1, 3); F = grid(n, m); N = normals(P, F); up = N[(n // 2) * m + m // 2, 1] > 0; F = F if up else F[:, ::-1]
        UV = np.stack([u * .4, v * .3], 2).reshape(-1, 2); o.add(P, UV, F, slot, tone); o.add(P - normals(P, F) * .012, UV, F[:, ::-1], slot, tone * .6)
    for q in (-1, 1):
        o.bar([(-.02, .08, q * .25), (-.02, -.32, q * .27)], .03, .008, CLOTH, up=OUT, sides=5, tone=LEATHER * .8, rough=0)
        g = np.linspace(-.6, np.pi + .6, 12); o.bar(np.stack([-.02 + .07 * np.cos(g), -.4 + .08 * np.sin(g), g * 0 + q * .27], 1), .014, .014, IRON, up=OUT, sides=5, seg=.03, rough=0, tone=.8); o.bar([(-.085, -.445, q * .27), (.045, -.445, q * .27)], .05, .014, IRON, sides=5, rough=0, tone=.8)
    s.join(o, R, at)


def bridle(s, at, out):
    """Headstall and reins looped over a peg."""
    at, out = A(*at), A(*out); e = np.cross(UP, out); s.bar([at - out * .02, at + out * .14 + UP * .03], .035, .035, up=UP + .01 * e, sides=6, tone=.8)
    for w, l, o in ((.13, .62, .05), (.09, .95, .08), (.17, .42, .1)):
        a = np.linspace(-np.pi / 2, np.pi * 1.5, 25); y = -l / 2 + l / 2 * np.sin(-a); s.bar(at + out * o + e * (w * np.cos(a) * (1 - .5 * (y > -.1)))[:, None] + UP * (y + .02)[:, None], .022, .007, CLOTH, up=out, sides=5, seg=.06, rough=0, tone=LEATHER * s.r.uniform(.55, 1.1))
    a = np.linspace(0, 2 * np.pi, 13)
    for q in (-1, 1): s.bar(at + out * .06 + e * (q * .1 + .03 * np.cos(a))[:, None] + UP * (-.6 + .03 * np.sin(a))[:, None], .01, .01, IRON, up=out, sides=5, seg=.03, rough=0, tone=.9)


def collar(s, at, R):
    a = np.linspace(0, 2 * np.pi, 27); o = Piece(9); o.bar(np.stack([.2 * np.cos(a), .3 * np.sin(a) * (1 + .1 * np.sin(a)), a * 0], 1), .11, .13, CLOTH, up=OUT, sides=8, square=2.3, seg=.09, rough=.004, tone=LEATHER * .75)
    for q in (-1, 1): o.bar([(q * .1, -.3, .07), (q * .24, 0, .07), (q * .09, .4, .07)], .035, .04, up=OUT, sides=6, tone=.6)
    s.join(o, R, at)


def stable_side(q):
    """One side of the aisle, drawn for x > 0 and turned about for the other. q: +1 east (fodder), -1 west (tack)."""
    s = Piece(880 + q); r = s.r; z = S_BAYS; X = lambda x: q * x
    posts = (*z, S_FRONT)
    for k, p in enumerate(posts):
        s.block((X(AISLE), .02, p), (.17, .16, .17), wear=.02, tone=1.05); s.bar([(X(AISLE), .1, p), (X(AISLE), S_EAVES + .35, p)], .26, .26, up=OUT, sides=16, tone=OAK, rough=.012)
        s.bar([(X(S_X), .5, p), (X(S_X), S_EAVES, p)], .24, .24, up=OUT, sides=16, tone=OAK); s.bar([(X(AISLE - .1), 2.75, p), (X(S_X), 2.75, p)], .2, .26, up=OUT, sides=16, tone=OAK)
        s.bar([(X(AISLE + .05), 2.02, p), (X(AISLE + .75), 2.68, p)], .13, .15, up=OUT, sides=16, tone=OAK)
        if k < 4: a, b = posts[k:k + 2] if k + 1 < len(posts) else (p, p); s.bar([(X(AISLE), 3.42, a), (X(AISLE), 3.42, b)], .24, .28, sides=16, tone=OAK)
    s.bar([(X(S_X), S_EAVES - .1, S_BACK - .1), (X(S_X), S_EAVES - .1, S_FRONT + .1)], .26, .26, sides=16, tone=OAK)
    # loft boards over the stalls, with hay to the rafters
    for x in np.arange(AISLE + .12, S_X - .05, .24): s.bar([(X(x), 2.91, S_BACK + .1), (X(x), 2.91, S_FRONT - .1)], .232, .05, sides=6, tone=r.uniform(.6, 1.), seg=1.)
    for c, h, d in ((-3.9, 1.35, 1.35), (-1.4, 1.1, 1.3), (.9, 1.3, 1.2), (3.2, .95, 1.15)): hay_heap(s, (X(3.5), 2.92, c), (1.28, d), h, 420, int(c * 10) + 60)
    for i, (P, N, U, C, F, k) in enumerate(s.parts):      # hay lies under the rafters, not through them
        if k in (THATCH, GRASS): P = P.copy(); P[:, 1] = np.maximum(2.9, np.minimum(P[:, 1], S_EAVES + S_RISE * (1 - np.abs(P[:, 0]) / S_X) - .12)); s.parts[i] = P, N, U, C, F, k
    # partitions, gates, mangers and racks
    for k in range(1, 4):
        for y in np.arange(.3, 1.5, .235): s.bar([(X(AISLE + .1), y, z[k]), (X(S_X - .1), y, z[k])], .05, .225, sides=6, tone=r.uniform(.65, 1.05), rough=.006, seg=.6)
        s.bar([(X(AISLE + .1), 1.62, z[k]), (X(3.6), 1.7, z[k]), (X(S_X - .1), 2.05, z[k])], .12, .13, sides=16, tone=OAK * 1.2)
    for k in range(3):
        a, b = z[k] + .17, z[k + 1] - .17; m = (a + b) / 2
        s.bar([(X(4.72), .74, a), (X(4.72), .74, b)], .06, .34, sides=6, tone=.8); s.bar([(X(4.98), .58, a), (X(4.98), .58, b)], .5, .05, sides=6, tone=.7); hay_heap(s, (X(4.95), .62, m), (.24, (b - a) / 2 - .1), .24, 70, k + 4)
        for y, x in ((1.5, 5.05), (2.2, 4.72)): s.bar([(X(x), y, a), (X(x), y, b)], .07, .07, sides=6, tone=.8)
        for c in np.arange(a + .1, b, .19): s.bar([(X(5.05), 1.5, c), (X(4.72), 2.2, c)], .035, .035, up=OUT, sides=5, tone=.9, rough=.003)
        hay_heap(s, (X(4.98), 1.52, m), (.17, (b - a) / 2 - .15), .62, 90, k + 9)
        if k == 2:      # a loose box, with a hung half gate
            for y in np.arange(.28, 1.2, .23): s.bar([(X(AISLE + .02), y, a), (X(AISLE + .02), y, b)], .045, .21, sides=6, tone=r.uniform(.7, 1.05), rough=.006)
            s.bar([(X(AISLE - .02), .25, a + .05), (X(AISLE - .02), 1.18, b - .05)], .12, .045, up=(q, 0, 0), sides=6, tone=.8)
            for y in (.35, 1.08): s.bar([(X(AISLE - .04), y, a - .1), (X(AISLE - .04), y, a + .7)], .06, .02, IRON, up=(q, 0, 0), sides=6, tone=.42, taper=(1.2, .5))
        else:           # standing stalls, closed with a slip rail and a chain
            s.bar([(X(AISLE), 1.14, a - .1), (X(AISLE), 1.14, b + .1)], .1, .11, sides=8, tone=1.)
            t = np.linspace(0, 1, 15); s.bar(np.stack([t * 0 + X(AISLE), .92 - .26 * (1 - (2 * t - 1) ** 2), a + (b - a) * t], 1), .028, .028, IRON, up=(q, 0, 0), sides=5, tone=.55, rough=.004, seg=.06)
        bedding(s, *sorted((X(AISLE + .15), X(S_X - .5))), a, b, 700)
        s.lathe([(.001, .02), (.12, .02), (.15, .3), (.135, .3), (.115, .06), (.001, .06)], WOOD, .85, 16, (X(2.6), .02, a + .3)); s.lathe([(.133, .1), (.139, .1), (.143, .14), (.137, .14)], IRON, .5, 16, (X(2.6), .02, a + .3)); s.lathe([(.14, .24), (.001, .24)], IRON, A(.3, .36, .4), 16, (X(2.6), .02, a + .3))
    return s


def tack_bay(s):
    """West front bay: saddles on their horses, bridles and collars on the wall, all seen over the half wall."""
    for i, (x, dye) in enumerate(((-4.75, A(.62, .11, .08)), (-3.85, A(.12, .27, .2)))):
        z = 3.65; s.bar([(x, 1.12, z - .42), (x, 1.12, z + .42)], .2, .2, sides=8, square=2.4, tone=.95)
        for q in (-1, 1): s.bar([(x - .26, 0, z + q * .34), (x, 1.08, z + q * .3)], .07, .07, up=OUT, sides=6, tone=.8); s.bar([(x + .26, 0, z + q * .34), (x, 1.08, z + q * .3)], .07, .07, up=OUT, sides=6, tone=.8)
        saddle(s, (x, 1.08, z), heading(np.pi / 2), dye)
    s.bar([(-5.08, 1.98, 2.95), (-5.08, 1.98, 4.4)], .05, .16, up=UP, sides=6, tone=.8)
    for z in (3.1, 3.55, 4.0): bridle(s, (-5.05, 1.98, z), (1, 0, 0))
    s.bar([(-5.1, 2.1, 2.86), (-2.6, 2.1, 2.86)], .16, .05, up=OUT, sides=6, tone=.8)
    for x in (-4.5, -3.75): collar(s, (x, 1.86, 2.98), turn((1, 0, 0), .05))
    bridle(s, (-3.1, 2.1, 2.88), (0, 0, 1))


def fodder_bay(s):
    """East front bay: the loft ladder, sacks, a barrel and a fork."""
    for z in (2.72, 3.22): s.bar([(2.5, 0, z), (2.62, 3.5, z)], .07, .09, up=OUT, sides=6, tone=.95)
    for y in np.arange(.3, 3.4, .3): s.bar([(2.51 + y * .034, y, 2.72), (2.51 + y * .034, y, 3.22)], .045, .045, sides=6, tone=1.05)
    barrel(s, (4.72, .46, 4.02), np.eye(3), 1.05)
    for x, y, z, a in ((3.62, .2, 3.95, .3), (4.05, .2, 3.35, 1.3), (3.75, .52, 3.62, .7), (4.65, .2, 3.2, .1)):
        k = Piece(int(x * 100)); t = np.linspace(-1, 1, 11); k.lathe(np.stack([.235 * (1 - np.abs(t) ** 3.5) ** .5 + .012, t * .4], 1), CLOTH, A(.92, .78, .54) * s.r.uniform(.8, 1.1), 18, R=turn((1, 0, 0), np.pi / 2), dent=.12)
        P, N, U, C, F, c = k.parts[0]; P = P * A(1.25, .72, 1); k.parts[0] = P, normals(P, F), U, C, F, c; s.join(k, heading(a), (x, y - .02, z))
    s.bar([(3.12, .02, 4.2), (3.3, 1.75, 4.32)], .034, .034, up=OUT, sides=6, square=2, tone=1.1); [s.bar([(3.3 + d * .3, 1.75, 4.32), (3.31 + d, 1.9, 4.33), (3.34 + d, 2.15, 4.35)], .02, .02, IRON, up=OUT, sides=5, tone=.6, seg=.06, rough=0) for d in (-.09, 0, .09)]


def stable_front(s):
    """Half walls each side of the opening, a boarded gable with the hay door open, and the hoist beam."""
    r = s.r; z = S_FRONT
    for q in (-1, 1):
        a, b = sorted((q * (AISLE + .02), q * S_X)); rect_wall_at(s, a, b, z); s.bar([(a, 1.0, z - .02), (b, 1.0, z - .02)], .42, .1, sides=8, tone=.95)
        s.bar([(q * (S_X - .1), 1.95, z), (q * (S_X - .85), 2.68, z)], .15, .15, up=OUT, sides=16, tone=OAK); s.bar([(q * 3.72, 1.02, z), (q * 3.72, 2.75, z)], .17, .17, up=OUT, sides=16, tone=OAK)
        boards(s, a, b, 2.75, S_EAVES + .1, z + .06, SILVER * .9)
        s.bar([(q * (AISLE - .02), 3.02, z), (q * (AISLE - .3), 3.3, z)], .14, .14, up=OUT, sides=16, tone=OAK)
    s.bar([(-S_X + .2, S_EAVES + .06, z + .06), (S_X - .2, S_EAVES + .06, z + .06)], .32, .3, up=OUT, sides=16, tone=OAK, rough=.018)
    hay = (-.85, .85, 4.1, 5.62)
    g = Piece(893); gable_boards(g, S_X - .06, S_EAVES + .2, S_RISE - .2, 0, SILVER, holes=[hay], truss=False); g.parts.pop(0); s.join(g, at=(0, 0, z + .06))
    for q in (-1, 1): s.bar([(q * (S_X + .02), S_EAVES - .06, z + .14), (0, S_EAVES + S_RISE - .13, z + .14)], .26, .14, up=OUT, sides=16, tone=OAK); s.bar([(q * .93, 3.55, z + .13), (q * .93, 5.75, z + .13)], .17, .14, up=OUT, sides=16, tone=OAK)
    for y in (4.05, 5.68): s.bar([(-1.05, y, z + .14), (1.05, y, z + .14)], .18, .18, up=OUT, sides=16, tone=OAK)
    for q in (-1, 1): shutter(s, (q * .98, 4.14, z + .2), (-q, 0, 0), OUT, .82, 1.46, 2.72, SILVER * .85, False)
    for x in np.arange(-1.2, 1.25, .24): s.bar([(x, 4.08, z - 1.5), (x, 4.08, z)], .23, .05, up=UP + .01 * SIDE, sides=6, tone=.8)
    hay_heap(s, (0, 4.1, z - .62), (.95, .82), 1.28, 700, 3); hay_heap(s, (.1, 4.02, z + .16), (.5, .2), .26, 160, 8)
    s.bar([(0, 6.1, z - 1.2), (0, 6.1, z + 1.12)], .17, .2, sides=16, tone=OAK); s.lathe([(.001, -.04), (.13, -.04), (.1, 0), (.13, .04), (.001, .04)], WOOD, .7, 16, (0, 5.88, z + .92), turn((0, 0, 1), np.pi / 2))
    s.bar([(0, 5.88, z + 1.05), (0, 4.35, z + 1.05)], .028, .028, CLOTH, up=OUT, sides=6, square=2, tone=A(.95, .75, .45), rough=.002); g = np.linspace(np.pi / 2, -np.pi * .9, 12); s.bar(np.stack([.07 * np.cos(g), 4.26 + .09 * np.sin(g), g * 0 + z + 1.05], 1), .024, .024, IRON, up=OUT, sides=6, seg=.03, rough=0, tone=.6)


def rect_wall_at(s, a, b, z, lo=-.75, hi=.98):
    o = Piece(int(a * 10 + z * 100) % 997 + 3); rect_wall(o, a, b, lo, hi, thick=.36, size=(.35, .8), wear=.034); s.join(o, at=(0, 0, z + .16)); i = Piece(o.r.integers(999)); rect_wall(i, -b, -a, lo, hi, thick=.2, size=(.35, .8), wear=.03); s.join(i, heading(np.pi), (0, 0, z - .18))


def stable_shell(s):
    """Stone foot, boarded sides and back."""
    for k, (turned, half, off) in enumerate(((np.pi / 2, 5.05, S_X), (-np.pi / 2, 5.05, S_X), (np.pi, S_X, -S_BACK))):
        o = Piece(901 + k); shift = 0 if k == 2 else (S_FRONT + S_BACK) / 2; rect_wall(o, -half - .1, half + .1, -.75, .82, thick=.36, size=(.35, .8), wear=.034)
        holes = [(-1.05, 1.05, 1.5, 2.6)] if k == 2 else [(c - .3, c + .3, 1.95, 2.45) for c in (-3.5, -.6, 2.2)]
        boards(o, -half, half, .8, S_EAVES + (-.06 if k < 2 else .24), 0, SILVER * .9, holes=holes); backing(o, -half, half, .8, S_EAVES + (-.02 if k < 2 else .24), -.06, holes)
        for a, b, lo, hi in holes:
            for y in (lo, hi): o.bar([(a - .16, y, -.02), (b + .16, y, -.02)], .1, .16, up=OUT, sides=8, tone=OAK)
            for x in (a - .05, b + .05): o.bar([(x, lo, -.02), (x, hi, -.02)], .1, .15, up=OUT, sides=8, tone=OAK)
        s.join(o, heading(turned), heading(turned) @ A(0, 0, off + .14) + A(0, 0, shift))
        inner = Piece(911 + k); boards(inner, -half + .1, half - .1, .8, S_EAVES, 0, A(.62, .52, .42), .2, [(-b, -a, lo, hi) for a, b, lo, hi in holes]); rect_wall(inner, -half + .1, half - .1, -.75, .82, thick=.2, size=(.35, .8), wear=.03); s.join(inner, heading(turned + np.pi), heading(turned) @ A(0, 0, off - .12) + A(0, 0, shift))
    g = Piece(921); gable_boards(g, S_X - .06, S_EAVES + .2, S_RISE - .2, 0, SILVER * .9, truss=False); g.parts.pop(0); s.join(g, heading(np.pi), (0, 0, S_BACK - .1))
    for q in (-1, 1): s.bar([(q * S_X, S_EAVES - .06, S_BACK - .18), (0, S_EAVES + S_RISE - .13, S_BACK - .18)], .24, .14, up=OUT, sides=16, tone=OAK)
    for p in S_BAYS[:1] + S_BAYS[1:]:      # trusses, open above the aisle
        s.bar([(-AISLE, 3.62, p), (AISLE, 3.62, p)], .24, .28, up=OUT, sides=16, tone=OAK)
        for q in (-1, 1): s.bar([(q * S_X, S_EAVES, p), (0, S_EAVES + S_RISE - .12, p)], .18, .2, up=OUT, sides=16, tone=OAK); s.bar([(q * (AISLE - .05), 3.05, p), (q * (AISLE - .5), 3.52, p)], .12, .13, up=OUT, sides=16, tone=OAK)
        s.bar([(0, 3.7, p), (0, S_EAVES + S_RISE - .2, p)], .18, .18, up=OUT, sides=16, tone=OAK)


def tie_rails(s):
    for q in (-1, 1):
        for x in (2.65, 4., 5.35): s.bar([(q * x, -.7, 5.72), (q * x, 1.14, 5.72)], .15, .15, up=OUT, sides=8, square=2.6, tone=OAK * 1.2, rough=.014)
        s.bar([(q * 2.5, 1.08, 5.72), (q * 4, 1.04, 5.72), (q * 5.5, 1.08, 5.72)], .115, .115, sides=8, square=2.3, tone=1.1, rough=.012)
        for x in (3.1, 3.55, 4.5, 4.95):
            a = np.linspace(0, 2 * np.pi, 13); s.bar(np.stack([q * x + .055 * np.cos(a), .965 + .055 * np.sin(a), a * 0 + 5.79], 1), .014, .014, IRON, up=OUT, sides=5, seg=.03, rough=0, tone=.6)
    s.bar([(-3.3, 1.13, 5.74), (-3.33, .8, 5.82), (-3.28, .45, 5.8)], .024, .024, CLOTH, up=SIDE, sides=6, square=2, seg=.07, tone=A(.95, .75, .45), rough=.002)
    # a hollowed log for water, behind the east rail
    for y, z in ((.36, 5.18), (.36, 5.54)): s.bar([(2.9, y, z), (5.1, y, z)], .07, .34, sides=8, tone=.8, rough=.01)
    for x in (2.92, 5.08): s.bar([(x, .36, 5.16), (x, .36, 5.56)], .08, .36, sides=8, tone=.7)
    s.bar([(2.9, .22, 5.36), (5.1, .22, 5.36)], .36, .06, sides=6, tone=.6); panel(s, (2.95, .47, 5.52), (2.1, 0, 0), (0, 0, -.32), A(.32, .4, .44), IRON, .004, .3)
    for x in (3.2, 4.8): s.block((x, .02, 5.36), (.14, .2, .23), wear=.03)


def south_stable():
    s = Piece(871); r = s.r
    # The way through is set stone, laid flush. The lot rises 0.13 m to the front, so the terrain covers its outer courses.
    z = -5.05
    while z < 4.95:
        d = r.uniform(.3, .46); x = -1.95 + r.uniform(0, .2)
        while x < 1.95: w = min(r.uniform(.3, .62), 1.98 - x); w > .14 and s.block((x + w / 2, -.062 + r.normal(0, .004), z + d / 2), (w / 2 - .012, .085, d / 2 - .012), wear=.012, fine=4, tone=r.uniform(.75, 1.1)); x += w
        z += d
    P = A([-5.2, .004, -5.2], [5.2, .004, -5.2], [5.2, .004, 4.6], [-5.2, .004, 4.6]); s.add(P, P[:, [0, 2]], np.array([[0, 2, 1], [0, 3, 2]]), STONE, A(.5, .4, .3))
    bedding(s, -1.8, 1.8, -5, 4.6, 900, .025)
    stable_shell(s); [s.join(stable_side(q)) for q in (-1, 1)]; tack_bay(s); fodder_bay(s); stable_front(s); tie_rails(s)
    roof = Piece(931); tiled(roof, 10.5, S_X, S_EAVES + .12, S_RISE, A(.86, .8, .72), .42, .004, WOOD); s.join(roof, at=(0, 0, -.1))
    s.bar([(-S_X + .3, S_EAVES + .2, S_BACK), (S_X - .3, S_EAVES + .2, S_BACK)], .3, .12, up=OUT, sides=8, tone=OAK)
    for z in (-2.45, .5): s.bar([(0, 3.5, z), (0, 3.4, z)], .02, .02, IRON, up=OUT, sides=5, tone=.4, rough=0); lamp(s, (0, 3.03, z))
    for z in (-5.76, 5.7): s.block((0, S_EAVES + .12 + S_RISE - .05, z), (.12, .12, .03), wear=.01, slot=WOOD, tone=.7)
    for q in (-1, 1): s.bar([(q * 2.12, 2.62, 4.8), (q * 2.12, 2.62, 5.28)], .03, .03, IRON, sides=6, tone=.42); lamp(s, (q * 2.12, 2.24, 5.2))
    # nothing may lean into the way through
    for i, (P, N, U, C, F, k) in enumerate(s.parts):
        c = P.mean(0)
        if abs(c[0]) > 1.9 and P[:, 1].max() > .15 and P[:, 1].min() < 3.2 and np.ptp(P[:, 0]) < 4.2:
            P = P.copy(); low = P[:, 1] < 3.05; P[low, 0] = np.sign(c[0]) * np.maximum(1.935, np.abs(P[low, 0])); s.parts[i] = P, N, U, C, F, k
    return weather(s, 0, .9)


MAKE = dict(badger_house=badger_house, caltrops_house=caltrops_house, south_stable=south_stable)
if __name__ == '__main__':
    if len(sys.argv) < 2 or any(n not in MAKE for n in sys.argv[2:]): sys.exit(__doc__)
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name in sys.argv[2:] or MAKE: MAKE[name]().save(out, name)
