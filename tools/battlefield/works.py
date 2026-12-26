"""Unfinished south curtain hoarding, aligned with wall_a. Run works.py <out dir>."""
import os
import sys
import numpy as np
from pieces import A, Piece, WOOD, heading


def works():
    s = Piece(715)
    xs = (-5.52, -3.63, -1.15, 1.1, 3.58, 5.50)
    outer, inner = -2.88, -1.81
    levels = (2.38, 4.85, 7.18)

    def pole(a, b, d=.135):
        s.bar([a, b], d, d, up=(0, 0, 1) if a[0] == b[0] and a[2] == b[2] else (0, 1, 0),
              square=2.35, sides=8, seg=.45, taper=(1, .89),
              tone=s.r.uniform(.62, 1.04), jag=(0, .035))

    # Sapling standards and lashed putlogs. Stop short of the middle buttress.
    for i, x in enumerate(xs):
        for z in (outer, inner):
            top = (8.46 if i < 5 else 5.94) + s.r.uniform(-.21, .24)
            pole((x, 0, z), (x, top, z), .177)
        for y in levels[:2 if i == 5 else 3]:
            pole((x, y, -3.1), (x, y, -1.37), .164)
            for dz in (-.145, .145):
                s.lathe([(.093, -.036), (.105, -.029), (.098, 0), (.105, .029),
                         (.093, .036)], WOOD, A(1.36, 1.17, .91), 10, (x, y + dz, outer))

    for k, y in enumerate(levels):
        end = 4 if k == 2 else 5
        for z in (outer, inner):
            pole((-5.72, y - .105, z), (xs[end] + .18, y - .105, z))
        # Stagger board ends over standards and leave the last bay unfinished.
        for j in range(4):
            split = 2 + j % 2
            z = -2.716 + .244 * j
            stop = end - int(k > 0 and j >= 2)
            for start, finish in ((0, split), (split, stop)):
                if start >= finish:
                    continue
                x0 = xs[start] + .012 if start else -5.69
                x1 = xs[finish] - .012 if finish != stop else xs[finish] + s.r.uniform(.1, .23)
                s.bar([(x0, y + .107, z), (x1, y + .107, z)], .237, .076,
                      tone=s.r.uniform(.78, 1.24), sides=8, seg=.45, jag=(0, .04))
        for i in range(1, end):
            if k == 1 and i in (1, 3):  # Leave the arrow loops clear.
                continue
            low = levels[k - 1] if k else .14
            pole((xs[i], low, -2.99), (xs[i + 1], y, -2.99), .115)
            if (i + k) % 2 == 0:
                pole((xs[i + 1], low, -2.78), (xs[i], y, -2.78), .11)
        if k == 0:
            continue
        pole((xs[0], y + 1., -2.98), (xs[end], y + 1., -2.98), .104)

    # Access ladder and piles of unlaid limestone.
    for x in (-4.98, -4.33):
        pole((x, 0, -3.08), (x, 8.37, -2.96), .096)
    for y in np.arange(.27, 8.2, .32):
        z = -3.12 + .12 * y / 8.37
        pole((-5.01, y, z), (-4.3, y, z), .073)
    for x, base, count in ((2.39, 0., 3), (-2.32, 5., 2), (-.08, 7.33, 1)):
        for row in range(count):
            for j in range(3 - row):
                at = (x + (j - 1 + row * .5) * .63, base + .154 + row * .313, -2.34)
                s.block(at, (.303, .157, .313), heading(s.r.uniform(-.07, .07)), wear=.032)
    return s


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    works().save(sys.argv[1], 'works')

