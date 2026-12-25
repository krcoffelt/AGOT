"""Timber hoardings for siege_town.gate. Run gallery_roof.py <out dir>."""
import os
import sys
import numpy as np
from pieces import A, IRON, WOOD, Piece, heading
from tumbleton import shingles_at


def beam(s, a, b, width, tone=.56, depth=None):
    up = (0, 0, 1) if a[0] == b[0] and a[2] == b[2] else (0, 1, 0)
    s.bar([a, b], width, depth or width, up=up, tone=tone, sides=8, seg=.45)


# All eight bays are drawn looking out along local +z.
SLOPE = np.tan(np.pi / 8)
EAVE = 5.68
HEIGHT = 5.10
BASE = 16.1


def bay(seed):
    s = Piece(seed)
    half = SLOPE * 5.1
    for y, size in ((13.12, .28), (14.67, .19), (15.99, .24)):
        beam(s, (-half, y, 5.1), (half, y, 5.1), size, .48)
    # Vertical weatherboards set outside the stone merlons.
    for i in range(20):
        x = half * ((i + .5) / 10 - 1)
        beam(s, (x, 13.14, 5.07), (x, 14.66, 5.07), half / 10 - .008,
             A(.83, .79, .73) * s.r.uniform(.74, 1.15), .094)
    for x in (-half, 0.):
        beam(s, (x, 12.91, 5.13), (x, 16.04, 5.13), .24)
        beam(s, (x * .8, 12.13, 4.22), (x, 13.1, 5.22), .21)
        beam(s, (x * .78, 13., 4.), (x, 13., 5.38), .24)
    for x in (-half / 2, half / 2):
        for sign in (-1, 1):
            beam(s, (x + sign, 15.29, 5.1), (x + sign * .4, 15.95, 5.1), .13)
    h = EAVE * SLOPE
    beam(s, (-h, BASE - .05, EAVE), (h, BASE - .05, EAVE), .16)
    for x in np.linspace(-h, h, 6, endpoint=False):
        beam(s, (x * .84, BASE - .21, EAVE * .84), (x, BASE, EAVE), .135)

    # The slates overlap a continuous octagonal underroof. Cover each hip
    # with a raised seam, hiding the cut ends of the narrowing courses.
    for k in range(30):
        z = EAVE * (1 - k / 30)
        y = BASE + HEIGHT * k / 30
        w = z * SLOPE
        n = max(1, round(2 * w / .26))
        p = np.array([((2 * i + 1 - n) * w / n, y, z) for i in range(n)])
        shingles_at(s, p, np.tile([1, 0, 0], (n, 1)), np.tile([0, HEIGHT, -EAVE], (n, 1)),
                    2 * w / n, .36, (.27, .31, .38), lost=.002)
    s.bar([(-h, BASE + .035, EAVE), (0, BASE + HEIGHT + .045, 0)],
          .155, .115, IRON, tone=.37, sides=8)
    return s


def gate_gallery():
    s = Piece(607)
    for index, x in enumerate((-8, 8)):
        at = (x, 0, 0)
        for k in range(8):
            s.join(bay(610 + index * 8 + k), heading(k * np.pi / 4), at)
        radius = EAVE / np.cos(np.pi / 8)
        s.lathe([(radius, BASE - .12), (radius, BASE), (.01, BASE + HEIGHT),
                 (.01, BASE + HEIGHT - .14), (radius, BASE - .12)],
                WOOD, .29, 8, at, heading(np.pi / 8))
        s.lathe([(.34, 20.96), (.13, 21.26), (.15, 21.33), (.08, 21.39),
                 (.012, 22.08)], IRON, .46, 12, at)

    # Face framing only. Keep both arrow slits and the arch unobstructed.
    for y in (8.33, 10.08):
        beam(s, (-4.4, y, 3.54), (4.4, y, 3.54), .21)
    for sign in (-1, 1):
        for x in (.26, 2.68, 3.72):
            beam(s, (sign * x, 8.3, 3.54), (sign * x, 10.1, 3.54), .19)
        beam(s, (sign * .26, 8.39, 3.53), (sign * 2.68, 10., 3.53), .16)
    return s


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    gate_gallery().save(sys.argv[1], 'gate_gallery')
