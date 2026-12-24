"""Make the Gullmarch coastal kit directly in the game's SMSH format (numpy and scipy).
Model here in metres, Z up. UV4 carries the spray mask and wind weight.
"""
from math import sin, cos, pi, tau
from pathlib import Path
from random import Random
import struct

import numpy as np

OUT = Path(__file__).resolve().parents[2] / 'unreal/Strand/Content/StrandData'
UP = np.array([0., 0., 1.])


def radial(a):
    return np.array([cos(a), sin(a), 0.])


def unit(d):
    return d / np.linalg.norm(d)


class Mesh:
    def __init__(self, lod):
        self.lod = lod
        self.verts, self.faces = [], []

    def vertex(self, p, n, uv, tone, leaf=0, flex=0):
        self.verts.append((p[0], p[2], -p[1], n[0], n[2], -n[1], *uv,
                           leaf, flex, 0, 0, 0, 0, 0, 0, min(1., tone)))

    def strip(self, a, width):
        b = a + width
        self.faces.extend([(a, a+1, b), (a+1, b+1, b)])

    def limb(self, path, radius, sides):
        # Transport the frame along the bend so that bark grain follows each fork.
        start = len(self.verts)
        axis = radial(.72)
        height = 0
        for i, pos in enumerate(path):
            d = unit(path[min(i+1, len(path)-1)] - path[max(0, i-1)])
            axis = unit(axis - d*np.dot(axis, d))
            side = np.cross(d, axis)
            if i:
                height += np.linalg.norm(pos-path[i-1])
            for k in range(sides+1):
                a = k*tau/sides
                n = axis*cos(a) + side*sin(a)
                p = pos + n*radius[i]*(1+.075*sin(5*a+.8*height)+.045*sin(3*a))
                self.vertex(p, n, (k/sides, -height/2.2), .54+.37*min(1, max(0, p[2])))
                if i and k:
                    self.strip(len(self.verts)-sides-3, sides+1)
        end = start + (len(path)-1)*(sides+1)
        for k in range(1, sides-1):
            self.faces.append((end, end+k, end+k+1))

    def spray(self, base, shoot, width, tilt, tone):
        # Cambered, overlapping sprays with a soft crown normal.
        d = unit(shoot)
        axis = unit(np.cross(UP, d))
        side = axis*cos(tilt) + np.cross(d, axis)*sin(tilt)
        normal = np.cross(d, side)
        cols = 2 if self.lod == 0 else 1
        for row in ([0, .53, 1] if self.lod == 0 else [0, 1]):
            for k in range(cols+1):
                x = k/cols-.5
                p = base + shoot*row + width*(side*x - normal*(.58*x*x+.105*sin(pi*row)))
                n = unit(UP*.82 + normal*.37 + d*.32 + side*x)
                self.vertex(p, n, (.006+.988*k/cols, .994-.988*row), tone*(.65+.35*row), 1, .18+.82*row)
                if row and k:
                    self.strip(len(self.verts)-cols-3, cols+1)

    def save(self, name):
        v = np.array(self.verts, dtype='<f4')
        f = np.array(self.faces, dtype='<u4')
        assert v.shape[1] == 17 and np.isfinite(v).all() and f.max() < len(v)
        assert np.allclose(np.linalg.norm(v[:, 3:6], axis=1), 1)
        a, b, c = v[f, :3].transpose(1, 0, 2)
        assert (np.linalg.norm(np.cross(b-a, c-a), axis=1) > 1.e-10).all()
        data = b'SMSH' + struct.pack('<II', len(v), f.size) + v.tobytes() + f.tobytes()
        (OUT / f'field_{name}_lod{self.lod}.smesh').write_bytes(data)
        return len(f)


def pine(m, name):
    lean, dead = name == 'lean', name == 'snag'
    rand = Random({'lean': 133, 'pine': 273, 'snag': 745}[name]).uniform
    h = 7.6 if lean else 6.7 if dead else 10.3
    sweep = 2.95 if lean else .88
    path = []
    for i in range(19):
        t = i/18
        path.append(np.array([sweep*t**1.62 + t*.24*sin(12*t), .27*sin(t*8)*t,
                              -.36+t*(h+.36)]) + radial(i*4.3)*rand(.015, .078))
    indices = list(range(0, 18, [1, 2, 3][m.lod])) + [18]
    m.limb([path[i] for i in indices],
           [.035+.29*(1-i/18)**.92+.16*np.exp(-i*2)+.061*dead for i in indices], [13, 8, 5][m.lod])
    if not m.lod:
        for j in range(8):
            d = radial(j*2.4)
            m.limb([path[1], d*.48+.035*UP, d*1.15-.19*UP], [.19, .13, .034], 6)

    for i in range(3, 19):
        t = i/18
        for j in range(2 if dead else 3):
            # Independent streams keep the same skeleton across the three LODs.
            r = Random(i*43+j+int(lean)*887).uniform
            a = i*2.4 + j*tau/3 + r(-.45, .45)
            d, across = radial(a), radial(a+pi/2)
            live = not dead and i >= (8 if lean else 6) and r(0, 1) > .13
            if not live and r(0, 1) < (.28 if dead else .57):
                continue
            extent = (.42 + 2.95*(1-t)**.57)*r(.69, 1.24)
            if lean:
                extent *= 1.25 + .45*cos(a)
            if not live:
                extent *= r(.29, .78) if dead else r(.08, .43)
            start = path[i] + (path[i-1]-path[i])*r(0, .8)
            slope = r(-.18, .19) + .65*t**4 if live else r(-.55, .75)
            elbow = start + extent*(r(.36,.65)*d + UP*(slope*.34+r(-.16,.08)) + across*r(-.19, .19))
            tip = start + extent*(d + UP*slope + across*r(-.23, .23))
            radius = .024 + extent*.022
            if not m.lod:
                mid = (start+elbow)*.5 + extent*(UP*r(-.07,.07) + across*r(-.04,.04))
                end = (tip+elbow)*.5 + extent*(UP*r(-.08,.06) + across*r(-.075,.075))
                m.limb([start, mid, elbow, end, tip], [radius*1.22, radius*.84, radius*.63, radius*.4, .011], 7)
            elif m.lod == 1 or dead or (live and i%2):
                m.limb([start, elbow, tip], [radius, radius*.64, .009], [6, 4, 3][m.lod])
            if not live:
                if m.lod == 0 and r(0, 1) < .66:
                    fork = d*r(.07,.24) + UP*r(-.27,.31) + across*r(-.32,.32)
                    m.limb([elbow, elbow + fork*extent, elbow+(fork*1.67+UP*.11)*extent],
                           [radius*.49, radius*.29, .006], 5)
                continue
            tone = r(.72, 1.05)
            if m.lod == 2:
                if i%2 or i == 18:
                    for tilt in (-.65, .67):
                        m.spray(start, tip-start+UP*.74+d*.93, extent*1.25+1.3, tilt, tone)
                continue
            for k in range(6 if m.lod == 0 else 3):
                f = .13+.82*k/(5 if m.lod == 0 else 2)
                base = start + (elbow-start)*min(1, f*2) + (tip-elbow)*max(0, f*2-1)
                size = (.48 + .30*extent)*r(.73, 1.21)*(1.34 if m.lod else 1)
                for sign in (-1, 1):
                    direction = d*r(.41, .95) + across*sign*r(.21, .78) + UP*r(-.16, .71)
                    if lean:
                        direction += radial(0)*.24
                    m.spray(base, size*direction, size*r(.72, 1.18), sign*r(-.3, 1.23), tone*r(.73, 1.12))
            m.spray(tip-.13*d, d*.63 + UP*r(.46, 1.05), .86, r(-.6, .6), tone)


def stone(m, center, axes, seed):
    from scipy.spatial import ConvexHull
    # Intersect chipped bedding planes, then round the arrises with a narrow bevel.
    r = Random(seed).uniform
    planes = []
    for z in [-1, 0, 1]:
        for k in range(7):
            d = radial(tau*k/7 + r(-.3, .3))
            planes.append(unit(d + UP*(z*r(.65, 1.42)+r(-.25, .25))) / r(.77, 1.16))
    planes += [UP/.83, -UP]
    points = np.array(planes)
    dual = ConvexHull(points)
    corners = dual.equations[:, :3] / -dual.equations[:, 3:]
    if m.lod == 0:
        corners = np.array([p*.89 + points[i]*.11 for p, ids in zip(corners, dual.simplices) for i in ids])
    elif m.lod == 2:
        corners = corners[::3]
    corners *= axes
    corners[:, 2] += corners[:, 0]*.13
    hull = ConvexHull(corners)
    tone = r(.68, 1)
    for ids, eq in zip(hull.simplices, hull.equations):
        n = eq[:3]
        a, b, c = corners[ids]
        if np.dot(np.cross(b-a, c-a), n) < 0:
            b, c = c, b
        x = unit(np.cross(UP if abs(n[2]) < .8 else radial(pi/2), n))
        y = np.cross(n, x)
        i = len(m.verts)
        for p in (a, b, c):
            normal = unit(n + .45*unit(p/axes))
            uv = (np.dot(p, x)*.68 + seed%7, -np.dot(p, y)*.68)
            m.vertex(p+center, normal, uv, tone*np.clip(.74+.64*p[2]/axes[2], .38, 1.))
        m.faces.append((i, i+1, i+2))


def understory(m, gorse):
    r = Random(315 if gorse else 701).uniform
    for i in range([70, 34, 13][m.lod] if gorse else [96, 45, 18][m.lod]):
        a = i*2.4
        d = radial(a)
        dist = r(0, 1)
        base = d*dist*(.49 if gorse else .38) - UP*.095
        height = (.98 if gorse else .73)*r(.52, 1.13)*(1-.46*dist)
        if gorse:
            m.spray(base, UP*height + d*r(.28, .68), r(.29, .62)*(1+m.lod*.34), r(-1, 1), r(.63, 1.03))
        else:
            width = r(.009, .023)*(1+m.lod*.52)
            side = radial(a+r(.4, 2.7))
            bend = d*r(.07, .53) + radial(0)*.14
            rows = [4, 3, 2][m.lod]
            for j in range(rows):
                f = j/(rows-1)
                p = base + bend*f*f + UP*height*(f+.24*sin(pi*f))
                for s in (-1, 1):
                    m.vertex(p + side*s*width*(.55-.5*f), unit(UP+d*.58+side*s*.2),
                             (s*.5+.5, 1-f), .34+.66*f, 0, f*f)
                if j:
                    m.strip(len(m.verts)-4, 2)


def groundcover(m, heather):
    # A spreading mat with a scalloped edge. Each crown has a different height.
    count = [12, 9, 6][m.lod]
    for k in range(count):
        r = Random(1501+k).uniform
        pos = radial(2.4*k)*r(.12, 1.25) - UP*.11
        height = r(.29, .68)
        if heather:
            pos *= .68
            for j in range([5, 3, 2][m.lod]):
                d = radial(2.4*j + k)
                m.spray(pos, d*r(.21,.51) + UP*height, (.54+.16*m.lod), r(-1,1), r(.65,.97))
            continue
        for j in range([20, 9, 4][m.lod]):
            d = radial(j*2.4 + k)
            root = pos + d*r(.01,.36)
            side = radial(j*2.4 + k + r(.55,2.36))
            bend = d*r(.16,.56) + radial(.2)*.14
            h = height*r(.6,1.31)
            width = r(.005,.016)*[1, 2, 5.6][m.lod]
            for t in ([0,.54,1] if not m.lod else [0,1]):
                for sign in (-1,1):
                    p = root + bend*t*t + UP*h*(t+.21*sin(t*pi))
                    n = unit(UP + d*.74 + side*sign*.32)
                    m.vertex(p + side*sign*width*(1-.91*t), n, (.5+.5*sign,1-t), .29+.67*t, 0,t*t)
                if t:
                    m.strip(len(m.verts)-4, 2)


def build(name, lod):
    m = Mesh(lod)
    if name in ('lean', 'pine', 'snag'):
        pine(m, name)
    elif name in ('slab', 'tor'):
        stone(m, UP*.19, (1.25, .83, 1.33) if name == 'tor' else (1.42, .91, .56), 810 if name == 'tor' else 952)
    elif name == 'shingle':
        r = Random(17).uniform
        for i in range([12, 6, 3][lod]):
            size = .145/(1+i*.36)
            stone(m, radial(2.4*i)*r(.04, .63), np.array([1, .78, .63])*size, 766+i)
    elif name in ('sward', 'heather'):
        groundcover(m, name == 'heather')
    else:
        understory(m, name == 'gorse')
    return m.save(name)


if __name__ == '__main__':
    for name in ('pine', 'lean', 'snag', 'tor', 'slab', 'shingle', 'marram', 'gorse', 'sward', 'heather'):
        print(name, [build(name, lod) for lod in range(3)])
