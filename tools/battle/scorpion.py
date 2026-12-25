"""Build the castle's scorpion: a mounted crossbow with its bolt, in Blender's Python module.

    pip install bpy numpy pillow
    python3 tools/battle/scorpion.py            writes the meshes, the winding rig and the textures into unreal/Strand
    python3 tools/battle/scorpion.py --draft    a quarter of the texture size, for looking at it
    python3 tools/battle/scorpion.py --rig      only the winding rig
    python3 tools/battle/scorpion.py --burnt    only the burnt colours, from the clean ones

Four meshes share one texture set, T_Scorpion_*:
  scorpion_base    the sleepers, post and bolt rack. Stands on the deck
  scorpion_yoke    the iron-shod fork. Turns with the aim. Same origin as the base
  scorpion_stock   beam, bow, string and windlass. Turns and tips about the trunnion, its origin. scorpion.sanim draws the bow, and breaks it
  scorpion_bolt    origin at the nock, point ahead
Everything is laid out in metres as (x to the left hand, u up, f ahead) and comes out in the battle's own axes.
"""
import math, random, struct, sys
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2] / 'unreal/Strand'
DRAFT = '--draft' in sys.argv
SIZE = 1024 if DRAFT else 4096
ROWS = 97                           # of the clip Draw
BROKEN = 25                         # rows of the clip Broke, which follows it
OAK, IRON, ROPE, STEEL, GILT, LEATHER = range(6)
BODY, ARM_L, ARM_R, STRING_L, STRING_R, SLIDE, WHEEL, LINE_L, LINE_R, TRIGGER = 0, 1, 5, 9, 10, 11, 12, 13, 14, 15
JOINTS = 16
PIVOT = 2.1                         # height of the trunnion over the deck, FScorpion::Pivot
SLACK, DRAWN = 1.36, -0.78          # where along the beam the string's claw is, loosed and drawn
STRING_U = 0.20
AXLE = (-0.10, -2.02)               # u, f of the windlass
DRUM = 0.088
GEAR = 0.165                        # metres of string for each radian of the wheels, FScorpion::Gear
random.seed(41)


def at(x, u, f): return Vector((x, -f, u))


class Part:
    """One mesh under construction. Pieces carry a grain direction in a UV layer, a tone, a material and joints."""
    def __init__(self, name):
        self.name = name; self.bm = bmesh.new(); self.grain = self.bm.loops.layers.uv.new('Grain'); self.tone = self.bm.faces.layers.float.new('tone')
        self.joint = [self.bm.verts.layers.float.new(f'j{i}') for i in range(JOINTS)]

    def add(self, piece, long, mat, joint=BODY, smooth=False, tone=None):
        """piece: a loose bmesh. long: its grain direction. joint: a number, or a function of position giving {joint: weight}."""
        long = Vector(long).normalized(); side = long.orthogonal().normalized(); up = long.cross(side); shift = random.random() * 40; t = random.random() if tone is None else tone
        verts = {}
        for v in piece.verts:
            w = verts[v] = self.bm.verts.new(v.co)
            for j, k in (joint(v.co) if callable(joint) else {joint: 1.}).items(): w[self.joint[j]] = k
        for f in piece.faces:
            try: g = self.bm.faces.new([verts[v] for v in f.verts])
            except ValueError: continue
            g.material_index = mat; g.smooth = smooth or f.smooth; g[self.tone] = t; n = f.normal; across = side if abs(n.dot(side)) < abs(n.dot(up)) else up
            for loop in g.loops: loop[self.grain].uv = (loop.vert.co.dot(long) + shift, loop.vert.co.dot(across) + shift * 1.7)
        piece.free()

    # ---- shapes
    def beam(self, a, b, w, h, mat=OAK, up=(0, 0, 1), bevel=0.014, joint=BODY, taper=1., wear=True, tone=None):
        """A squared timber or bar from a to b, w wide and h high, with worn corners."""
        a, b = Vector(a), Vector(b); long = (b - a).normalized(); up = Vector(up); side = up.cross(long)
        if side.length < 1e-3: side = Vector((1, 0, 0)).cross(long)
        side.normalize(); up = long.cross(side); m = bmesh.new(); n = max(1, int((b - a).length / 0.45)) if mat == OAK and wear else 1; rings = []
        for i in range(n + 1):
            k = i / n; s = 1 + (taper - 1) * k; c = a.lerp(b, k); wob = 0.0035 if mat == OAK and wear and 0 < i < n else 0
            rings.append([m.verts.new(c + side * (x * w * s / 2 + random.uniform(-wob, wob)) + up * (y * h * s / 2 + random.uniform(-wob, wob))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for r, q in zip(rings, rings[1:]):
            for i in range(4): m.faces.new((r[i], r[(i + 1) % 4], q[(i + 1) % 4], q[i]))
        m.faces.new(rings[0][::-1]); m.faces.new(rings[-1]); m.normal_update()
        edges = [e for e in m.edges if e.calc_face_angle(0) > 0.6]
        if bevel: bmesh.ops.bevel(m, geom=edges, offset=min(bevel, w * 0.3, h * 0.3), segments=2, profile=0.6, affect='EDGES'); m.normal_update()
        self.add(m, long, mat, joint, tone=tone)

    def rod(self, points, radius, sides=12, mat=IRON, joint=BODY, caps=True, twist=0., lobes=0, tone=None):
        """A round bar or rope along points. radius is a number or one for each point; lobes gives a rope its strands."""
        p = [Vector(q) for q in points]; m = bmesh.new(); rings = []; side = None; run = 0.
        for i, c in enumerate(p):
            d = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized(); side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized(); up = d.cross(side); r = radius[i] if hasattr(radius, '__len__') else radius
            if i: run += (c - p[i - 1]).length
            ring = []
            for k in range(sides):
                a = k * math.tau / sides; s = r * (1 + (0.16 * math.cos(lobes * (a - run * twist)) if lobes else 0)); ring.append(m.verts.new(c + (side * math.cos(a) + up * math.sin(a)) * s))
            rings.append(ring)
        for r, q in zip(rings, rings[1:]):
            for i in range(sides): m.faces.new((r[i], r[(i + 1) % sides], q[(i + 1) % sides], q[i])).smooth = True
        if caps: m.faces.new(rings[0][::-1]); m.faces.new(rings[-1])
        m.normal_update(); self.add(m, p[-1] - p[0] if (p[-1] - p[0]).length > 1e-3 else (0, 0, 1), mat, joint, tone=tone)

    def lathe(self, centre, axis, profile, sides=24, mat=IRON, joint=BODY, tone=None):
        """Turned work: profile is a list of (distance along the axis, radius)."""
        axis = Vector(axis).normalized(); side = axis.orthogonal().normalized(); up = axis.cross(side); m = bmesh.new(); rings = []
        for d, r in profile: rings.append([m.verts.new(Vector(centre) + axis * d + (side * math.cos(k * math.tau / sides) + up * math.sin(k * math.tau / sides)) * max(r, 1e-4)) for k in range(sides)])
        for a, (r, q) in enumerate(zip(rings, rings[1:])):
            for i in range(sides): m.faces.new((r[i], r[(i + 1) % sides], q[(i + 1) % sides], q[i])).smooth = True
        m.faces.new(rings[0][::-1]); m.faces.new(rings[-1]); m.normal_update()
        for e in m.edges: e.smooth = e.calc_face_angle(0) < 0.6
        self.add(m, axis, mat, joint, tone=tone)

    def stud(self, centre, out, r=0.016, joint=BODY, mat=IRON):
        self.lathe(Vector(centre) - Vector(out).normalized() * 0.004, out, [(0, r * 1.25), (r * 0.25, r * 1.2), (r * 0.7, r * 0.8), (r * 0.9, r * 0.25)], 8, mat, joint)

    def plate(self, outline, normal, thick, mat=IRON, joint=BODY, bevel=0.004, tone=None):
        """A flat piece cut to an outline, which runs counterclockwise seen from the normal's side."""
        n = Vector(normal).normalized(); m = bmesh.new(); top = [m.verts.new(Vector(p) + n * thick) for p in outline]; low = [m.verts.new(p) for p in outline]; N = len(top)
        m.faces.new(top); m.faces.new(low[::-1])
        for i in range(N): m.faces.new((low[i], low[(i + 1) % N], top[(i + 1) % N], top[i]))
        bmesh.ops.recalc_face_normals(m, faces=m.faces); m.normal_update()
        if bevel: bmesh.ops.bevel(m, geom=[e for e in m.edges if all(v in top for v in e.verts)], offset=bevel, segments=1, affect='EDGES'); m.normal_update()
        self.add(m, Vector(outline[1]) - Vector(outline[0]), mat, joint, tone=tone)

    def hoop(self, f, w, low, high, thick=0.012, wide=0.055, mat=IRON):
        """An iron band round the beam, forged from four straps with studs in its cheeks."""
        for s in (-1, 1):
            self.beam(at(s * (w / 2 + thick / 2), low - thick, f), at(s * (w / 2 + thick / 2), high + thick, f), wide, thick, mat, up=(1, 0, 0), bevel=0.003)
            for u in (low + 0.045, high - 0.045): self.stud(at(s * (w / 2 + thick), u, f), (s, 0, 0), 0.013)
        for u in (low - thick / 2, high + thick / 2): self.beam(at(-w / 2 - thick, u, f), at(w / 2 + thick, u, f), wide, thick, mat, bevel=0.003)


# ---------------------------------------------------------------- the bow's motion
ARM = [(0.10, 2.10), (0.34, 2.17), (0.62, 2.18), (0.92, 2.14), (1.22, 2.05), (1.52, 1.92), (1.82, 1.745), (2.10, 1.55), (2.30, 1.385), (2.42, 1.33)]      # the braced limb, x and f
TIP = (2.36, 1.345)
HINGES = [(0.30, 2.16), (0.80, 2.16), (1.30, 2.02), (1.80, 1.76)]
SHARE = [0.20, 0.29, 0.29, 0.22]                                             # how the bend is divided along the limb
STRING = math.hypot(TIP[0], TIP[1] - SLACK)


def spin(centre, angle):      # about the vertical axis in (x, f): positive carries a left-hand limb backward
    c, s = math.cos(angle), math.sin(angle); m = np.eye(3); m[:2, :2] = [[c, s], [-s, c]]; m[:2, 2] = np.array(centre) - m[:2, :2] @ np.array(centre); return m


def limb(total):
    out, m = [], np.eye(3)
    for h, share in zip(HINGES, SHARE): m = m @ spin(h, total * share); out.append(m)
    return out


def bend_for(claw):
    lo, hi = 0., 1.9
    for _ in range(40):
        mid = (lo + hi) / 2; tip = limb(mid)[-1] @ np.array([*TIP, 1]); lo, hi = (mid, hi) if math.hypot(tip[0], tip[1] - claw) > STRING else (lo, mid)
    return (lo + hi) / 2


def lift(m):      # an (x, f) motion as a matrix over (x, y up, z ahead)
    out = np.eye(4); out[np.ix_([0, 2, 3], [0, 2, 3])] = np.vstack([m[:2], [0, 0, 1]]); return out


def stretch(a, b, p, q):
    """Carry the segment a-b onto p-q, stretching it only lengthwise."""
    a, b, p, q = (np.array(v, float) for v in (a, b, p, q)); d, e = b - a, q - p; L, M = np.linalg.norm(d), np.linalg.norm(e); d, e = d / L, e / M
    v = np.cross(d, e); c = d @ e; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); R = np.eye(3) + K + K @ K / (1 + c); m = np.eye(4); m[:3, :3] = R @ (np.eye(3) + (M / L - 1) * np.outer(d, d)); m[:3, 3] = p - m[:3, :3] @ a; return m


LINE = 0.085      # how far the windlass ropes run beside the middle
def rig():
    rows = np.zeros((ROWS, JOINTS, 3, 4), '<f4')
    for r in range(ROWS):
        k = r / (ROWS - 1); claw = SLACK + (DRAWN - SLACK) * k; total = bend_for(claw); M = [np.eye(4) for _ in range(JOINTS)]; arm = limb(total); flip = np.diag([-1., 1, 1, 1])
        for i, m in enumerate(arm): M[ARM_L + i] = lift(m); M[ARM_R + i] = flip @ lift(m) @ flip
        tip = arm[-1] @ np.array([*TIP, 1])
        M[STRING_L] = stretch((TIP[0], STRING_U, TIP[1]), (0, STRING_U, SLACK), (tip[0], STRING_U, tip[1]), (0, STRING_U, claw)); M[STRING_R] = flip @ M[STRING_L] @ flip
        M[SLIDE][2, 3] = claw - SLACK
        a = (SLACK - claw) / GEAR; c, s = math.cos(a), math.sin(a); u, f = AXLE; W = np.eye(4); W[1:3, 1:3] = [[c, s], [-s, c]]; W[1:3, 3] = np.array([u, f]) - W[1:3, 1:3] @ np.array([u, f]); M[WHEEL] = W
        for j, x in ((LINE_L, LINE), (LINE_R, -LINE)): M[j] = stretch((x, 0.02, SLACK - 0.17), (x, AXLE[0] + DRUM, AXLE[1]), (x, 0.02, claw - 0.17), (x, AXLE[0] + DRUM, AXLE[1]))
        pull = 0.42 * (1 - min(1, k * 1.0 / 0.05)) ; c, s = math.cos(pull), math.sin(pull); T = np.eye(4); T[1:3, 1:3] = [[c, s], [-s, c]]; o = np.array([-0.17, -0.98]); T[1:3, 3] = o - T[1:3, 1:3] @ o; M[TRIGGER] = T
        rows[r] = np.stack(M)[:, :3]
    return np.concatenate([rows, broke(rows[-1])])


def broke(start):
    """The rope burns through: the string is gone, the left limb springs straight and the right one splits at its root and hangs."""
    out = np.repeat(start[None], BROKEN, 0); four = lambda m: np.vstack([m, [0, 0, 0, 1]]); held = [four(m) for m in start]; flip = np.diag([-1., 1, 1, 1])
    for r in range(BROKEN):
        t = r / (BROKEN - 1); spring = bend_for(DRAWN) * max(0., 1 - 5 * t) * math.cos(9 * t); arm = [lift(m) for m in limb(spring - 0.05 * t)]; fall = 1.05 * min(1., t * 1.35) ** 2 * (1 - 0.06 * math.sin(16 * t) * (t > .74)); c, s = math.cos(fall), math.sin(fall)
        for i in range(4):
            out[r, ARM_L + i] = arm[i][:3]; droop = np.eye(4)
            if i > 0:      # turns down about a point a third of the way out
                h = np.array([-HINGES[1][0], 0., HINGES[1][1]]); droop[:2, :2] = [[c, -s], [s, c]]; droop[:3, 3] = h - droop[:3, :3] @ h
            out[r, ARM_R + i] = (droop @ flip @ arm[i] @ flip)[:3]
        for j, end in ((STRING_L, (0, STRING_U, SLACK)), (STRING_R, (0, STRING_U, SLACK)), (LINE_L, (LINE, AXLE[0], AXLE[1])), (LINE_R, (-LINE, AXLE[0], AXLE[1]))): out[r, j] = held[j][:3] if r == 0 else np.hstack([np.eye(3) * 1e-4, np.array([[end[0]], [end[1] - .12], [end[2]]])])
    return out


def bank(rows): return b'SANM' + struct.pack('<III', JOINTS, 2, len(rows)) + struct.pack('<16sIIf', b'Draw', 0, ROWS - 1, 1.) + struct.pack('<16sIIf', b'Broke', ROWS, len(rows) - 1, 0.9) + rows.astype('<f4').tobytes()


def char():
    """The same colours after a fire: black, cracked, and grey with ash where the wood stood proud."""
    from PIL import Image, ImageFilter
    folder = ROOT / 'Art/Textures'; a = np.asarray(Image.open(folder / 'T_Scorpion_BaseColor.jpg').convert('RGB').resize((2048, 2048), Image.LANCZOS)).astype(np.float32) / 255; grey = a.mean(2); r = np.random.default_rng(8); ash = np.zeros((2048, 2048), np.float32)
    for size, weight in ((16, .5), (64, .3), (256, .2)): ash += weight * np.asarray(Image.fromarray((r.random((size, size)) * 255).astype(np.uint8)).resize((2048, 2048), Image.BICUBIC)).astype(np.float32) / 255
    fine = np.asarray(Image.fromarray((grey * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32) / 255; edge = np.clip((grey - fine) * 9 + .5, 0, 1); ash = np.clip((ash - .52) * 7, 0, 1) * edge
    out = (a * .16 + grey[..., None] * np.array([.16, .145, .13], np.float32) * .8) * (.35 + 1.1 * edge[..., None]); out = out * (1 - ash[..., None] * .7) + np.array([.42, .40, .38], np.float32) * ash[..., None] * .7
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(folder / 'T_ScorpionBurnt_BaseColor.jpg', quality=92, subsampling=0)


# ---------------------------------------------------------------- the machine
def base():
    p = Part('scorpion_base')
    # two crossed sleepers, halved over each other, with feet and iron ends
    for a in (0.25 * math.pi, 0.75 * math.pi):
        d = Vector((math.cos(a), math.sin(a), 0)); p.beam(d * -1.75 + Vector((0, 0, 0.17)), d * 1.75 + Vector((0, 0, 0.17)), 0.27, 0.23, bevel=0.02)
        for s in (-1, 1):
            e = d * s
            p.beam(e * 1.42 + Vector((0, 0, 0.03)), e * 1.78 + Vector((0, 0, 0.03)), 0.36, 0.07, bevel=0.012)
            p.beam(e * 1.60 + Vector((0, 0, 0.291)), e * 1.765 + Vector((0, 0, 0.291)), 0.285, 0.014, IRON, bevel=0.003); p.beam(e * 1.757 + Vector((0, 0, 0.06)), e * 1.771 + Vector((0, 0, 0.06)) + Vector((0, 0, 0.23)), 0.285, 0.014, IRON, up=e, bevel=0.003)
            for k in (-1, 1): p.stud(e * 1.68 + d.orthogonal().normalized() * 0 + Vector((-d.y, d.x, 0)) * k * 0.09 + Vector((0, 0, 0.298)), (0, 0, 1), 0.018)
            # the braces, footed in a notched cleat and pinned to the post
            p.beam(e * 1.30 + Vector((0, 0, 0.27)), e * 0.17 + Vector((0, 0, 1.30)), 0.15, 0.17, bevel=0.016)
            p.beam(e * 1.22 + Vector((0, 0, 0.335)), e * 1.50 + Vector((0, 0, 0.335)), 0.25, 0.11, bevel=0.014)
            n = Vector((-d.y, d.x, 0)); q = e * 0.36 + Vector((0, 0, 1.13)); p.rod([q - n * 0.11, q + n * 0.11], 0.017, 10)
            for k in (-1, 1): p.stud(q + n * k * 0.105, n * k, 0.024)
            c = e * 1.12 + Vector((0, 0, 0.43)); p.beam(c - Vector((0, 0, 0.0)) - n * 0.088, c + n * 0.088, 0.05, 0.20, IRON, up=(e * -1.03 + Vector((0, 0, 1.13))).normalized().cross(n), bevel=0.003)
    # the post: eight-sided, ironed at both ends, with a collar the yoke turns on
    eighth = math.pi / 8; m = bmesh.new(); rings = []
    for z, r in ((0.05, 0.255), (0.70, 0.245), (1.00, 0.235), (1.40, 0.23)): rings.append([m.verts.new((r * math.cos(eighth + k * math.pi / 4), r * math.sin(eighth + k * math.pi / 4), z)) for k in range(8)])
    for r, q in zip(rings, rings[1:]):
        for i in range(8): m.faces.new((r[i], r[(i + 1) % 8], q[(i + 1) % 8], q[i]))
    m.faces.new(rings[-1]); m.normal_update(); bmesh.ops.bevel(m, geom=[e for e in m.edges if abs((e.verts[0].co - e.verts[1].co).normalized().z) > 0.8], offset=0.016, segments=2, affect='EDGES'); m.normal_update(); p.add(m, (0, 0, 1), OAK)
    for z in (0.42, 0.80, 1.36): p.lathe((0, 0, z), (0, 0, 1), [(0, 0.262), (0.004, 0.268), (0.056, 0.268), (0.06, 0.262)], 32)
    p.lathe((0, 0, 1.40), (0, 0, 1), [(0, 0.24), (0.0, 0.33), (0.012, 0.345), (0.045, 0.345), (0.055, 0.335), (0.055, 0.2)], 40)
    # rope lashed round the crossing
    for k in range(7): p.rod([Vector((0.285 * math.cos(t), 0.285 * math.sin(t), 0.52 + k * 0.034 + 0.034 * t / math.tau)) for t in np.linspace(0, math.tau, 30)], 0.018, 8, ROPE, caps=False, lobes=3, twist=26)
    # the rack beside it, with four bolts standing ready, and a bucket of pitch-black water
    x0 = at(2.25, 0, -1.15)
    for s in (-1, 1):
        for g in (-1, 1): p.beam(x0 + Vector((g * 0.30, s * 0.62, 0)), x0 + Vector((g * 0.05, s * 0.62, 1.32)), 0.085, 0.085)
        p.beam(x0 + Vector((-0.27, s * 0.62, 0.22)), x0 + Vector((0.27, s * 0.62, 0.22)), 0.07, 0.09)
    p.beam(x0 + Vector((0, -0.74, 1.30)), x0 + Vector((0, 0.74, 1.30)), 0.13, 0.09); p.beam(x0 + Vector((-0.2, -0.70, 0.31)), x0 + Vector((-0.2, 0.70, 0.31)), 0.26, 0.05)
    for k in range(4):
        y = -0.45 + 0.3 * k; a, b = x0 + Vector((-0.20, y, 0.34)), x0 + Vector((-0.055 - 0.01 * (k % 2), y + 0.03, 1.36)); bolt(p, a, (b - a).normalized(), BODY)
    c = at(-1.95, 0, -1.6); p.lathe(c, (0, 0, 1), [(0, 0.15), (0.0, 0.165), (0.34, 0.20), (0.36, 0.20), (0.36, 0.182), (0.27, 0.172), (0.27, 0.0)], 20, OAK)
    for z, r in ((0.05, 0.172), (0.27, 0.196)): p.lathe(c + Vector((0, 0, z)), (0, 0, 1), [(0, r), (0.002, r + 0.006), (0.032, r + 0.008), (0.034, r)], 24)
    p.rod([c + Vector((0.2 * math.cos(t), 0.03, 0.35 + 0.19 * math.sin(t))) for t in np.linspace(0, math.pi, 14)], 0.008, 8)
    # a coil of spare rope on the deck
    for k in range(4): p.rod([at(-2.05, 0.03 + 0.036 * k, -0.95) + Vector(((0.21 - 0.012 * k) * math.cos(t), (0.21 - 0.012 * k) * math.sin(t), 0.008 * math.sin(3 * t + k))) for t in np.linspace(0, math.tau, 34)], 0.021, 8, ROPE, caps=False, lobes=3, twist=24)
    return p


def yoke():
    p = Part('scorpion_yoke'); z = 1.46
    p.lathe((0, 0, z), (0, 0, 1), [(0, 0.20), (0.0, 0.32), (0.01, 0.335), (0.05, 0.335), (0.06, 0.32), (0.06, 0.0)], 40)
    p.beam(at(0, z + 0.14, -0.36), at(0, z + 0.14, 0.36), 0.50, 0.17, bevel=0.02)
    for s in (-1, 1):
        x = s * 0.285
        # cheeks taper up to the trunnion, with a strap that runs over the top
        side = [(-0.30, z + 0.07), (0.30, z + 0.07), (0.25, z + 0.34), (0.15, PIVOT + 0.02), (0.09, PIVOT + 0.10), (-0.09, PIVOT + 0.10), (-0.15, PIVOT + 0.02), (-0.25, z + 0.34)]
        p.plate([at(x - 0.055, u, f) for f, u in side], (1, 0, 0), 0.11, OAK, bevel=0.012)
        strap = [(-0.045, z + 0.05), (0.045, z + 0.05), (0.045, PIVOT - 0.10), (0.115, PIVOT - 0.02), (0.115, PIVOT + 0.05), (0.06, PIVOT + 0.115), (-0.06, PIVOT + 0.115), (-0.115, PIVOT + 0.05), (-0.115, PIVOT - 0.02), (-0.045, PIVOT - 0.10)]
        q = x + s * 0.055; p.plate([at(q, u, f) for f, u in strap], (s, 0, 0), 0.013)
        for u in (z + 0.12, z + 0.26, z + 0.40): p.stud(at(q + s * 0.013, u, 0), (s, 0, 0), 0.017)
        p.lathe(at(q, PIVOT, 0), (s, 0, 0), [(0, 0.085), (0.03, 0.085), (0.036, 0.078), (0.036, 0.055), (0.075, 0.052), (0.082, 0.044)], 24)
        for g in (-1, 1):
            p.beam(at(x, z + 0.24, g * 0.225), at(x, z + 0.24, g * 0.45), 0.10, 0.13, bevel=0.012); p.beam(at(x - 0.07, z + 0.14, g * 0.30), at(x + 0.07, z + 0.14, g * 0.30), 0.05, 0.195, IRON, bevel=0.003)
    p.rod([at(-0.40, z + 0.245, 0.40), at(0.40, z + 0.245, 0.40)], 0.018, 10); p.rod([at(-0.40, z + 0.245, -0.40), at(0.40, z + 0.245, -0.40)], 0.018, 10)
    # the quadrant that holds the tilt: a toothed iron arc under the beam
    arc = np.linspace(-0.25, 1.35, 30); R = 0.56
    for s in (-1, 1): p.rod([at(s * 0.19, PIVOT - (R - 0.03) * math.cos(a), -(R - 0.03) * math.sin(a)) for a in arc if PIVOT - (R - 0.03) * math.cos(a) > z + 0.2], 0.012, 8)
    return p


def bolt(p, nock, way, joint=BODY):
    """3.9 m of ash with a barbed iron head and three stiff vanes."""
    way = Vector(way).normalized(); side = way.orthogonal().normalized(); up = way.cross(side); nock = Vector(nock); Q = lambda d, a=0., r=0.: nock + way * d + (side * math.cos(a) + up * math.sin(a)) * r
    p.rod([Q(0), Q(0.06), Q(0.75), Q(2.2), Q(3.32)], [0.027, 0.031, 0.036, 0.036, 0.029], 12, OAK, joint, tone=0.92)
    p.rod([Q(-0.012), Q(0.055)], 0.034, 12, IRON, joint)
    # socket, neck and a four-edged point
    p.lathe(Q(3.20), way, [(0, 0.030), (0.0, 0.037), (0.02, 0.040), (0.05, 0.036), (0.20, 0.029), (0.24, 0.031), (0.26, 0.026), (0.42, 0.021)], 14, STEEL, joint)
    m = bmesh.new(); ring = lambda d, r: [m.verts.new(Q(d, k * math.pi / 2 + 0.4, r if k % 2 == 0 else r * 0.62)) for k in range(4)]; R = [ring(3.55, 0.020), ring(3.60, 0.055), ring(3.67, 0.052), ring(3.92, 0.004)]
    for r, q in zip(R, R[1:]):
        for i in range(4): m.faces.new((r[i], r[(i + 1) % 4], q[(i + 1) % 4], q[i]))
    m.faces.new(R[0][::-1]); m.faces.new(R[-1]); m.normal_update(); p.add(m, way, STEEL, joint)
    # barbs in three crowns, swept back, so that it will not come out again
    for c, d in enumerate((3.52, 3.41, 3.30)):
        for k in range(3):
            a = k * math.tau / 3 + c * 0.7 + 0.2; r = 0.022; tip = Q(d - 0.115, a, 0.088 + 0.008 * c)
            m = bmesh.new(); t = [m.verts.new(Q(d + 0.045, a, r)), m.verts.new(Q(d - 0.03, a + 0.42, r)), m.verts.new(Q(d - 0.05, a, r)), m.verts.new(Q(d - 0.03, a - 0.42, r)), m.verts.new(tip)]
            for i in range(4): m.faces.new((t[i], t[(i + 1) % 4], t[4]))
            bmesh.ops.recalc_face_normals(m, faces=m.faces); m.normal_update(); p.add(m, way, STEEL, joint)
    # vanes of boiled leather, tapering to the front, bound on with cord
    for k in range(3):
        a = k * math.tau / 3 + math.pi / 2; n = (side * -math.sin(a) + up * math.cos(a)); cut = [(0.10, 0.028), (0.70, 0.028), (0.52, 0.075), (0.16, 0.125), (0.075, 0.110)]
        p.plate([Q(d, a, r) - n * 0.004 for d, r in cut], n, 0.008, LEATHER, joint, bevel=0.002)
    for d in (0.085, 0.715, 3.14):
        for i in range(4): p.lathe(Q(d + i * 0.011), way, [(0, 0.033), (0.003, 0.040), (0.008, 0.040), (0.011, 0.033)], 12, ROPE, joint)


def weights(sign):      # along a limb: neighbouring joints share the wood between their hinges
    def of(co):
        x = abs(co.x); first = ARM_L if sign > 0 else ARM_R; marks = [h[0] for h in HINGES]; out = {}
        if x <= marks[0] - 0.12: return {BODY: 1.}
        for i, h in enumerate(marks):
            half = 0.12 if i == 0 else 0.24; k = min(1, max(0, (x - h + half) / (2 * half))); k = k * k * (3 - 2 * k); before = BODY if i == 0 else first + i - 1
            if k < 1: return {before: 1 - k, first + i: k} if k > 0 else {before: 1.}
        return {first + 3: 1.}
    return of


def stock():
    p = Part('scorpion_stock')
    # keel, two cheeks and the rails that carry the bolt
    p.beam(at(0, -0.115, -2.38), at(0, -0.115, 2.02), 0.20, 0.15, bevel=0.018)
    for s in (-1, 1):
        p.beam(at(s * 0.125, -0.02, -2.22), at(s * 0.125, -0.02, 2.30), 0.095, 0.24, bevel=0.014)
        p.beam(at(s * 0.088, 0.135, -1.42), at(s * 0.088, 0.135, 2.42), 0.085, 0.072, bevel=0.010); p.beam(at(s * 0.088, 0.177, -1.40), at(s * 0.088, 0.177, 2.40), 0.052, 0.011, IRON, bevel=0.003)
        for f in np.arange(-1.2, 2.3, 0.35): p.stud(at(s * 0.088, 0.183, f), (0, 0, 1), 0.009)
        p.beam(at(s * 0.125, -0.165, -0.52), at(s * 0.125, -0.165, 0.60), 0.10, 0.075, bevel=0.012)      # thicker where the trunnion passes through
        p.lathe(at(s * 0.17, 0, 0), (s, 0, 0), [(0, 0.10), (0.012, 0.10), (0.018, 0.09), (0.018, 0.045), (0.12, 0.045)], 24)
        for k in range(6): a = k * math.tau / 6; p.stud(at(s * 0.182, 0.075 * math.sin(a), 0.075 * math.cos(a)), (s, 0, 0), 0.009)
    p.beam(at(0, 0.03, -2.0), at(0, 0.03, 2.2), 0.16, 0.10, bevel=0.006)
    for f in (-1.55, -0.62, 0.42, 1.12, 1.66): p.hoop(f, 0.345, -0.195 if abs(f) < 0.6 or f == -0.62 else -0.19, 0.102)
    # the prow: a block of oak in an iron cage through which the bow passes
    for s in (-1, 1):
        p.beam(at(s * 0.205, -0.02, 1.86), at(s * 0.205, -0.02, 2.46), 0.115, 0.40, bevel=0.022)
        cage = [(1.90, -0.20), (2.42, -0.20), (2.475, -0.12), (2.475, 0.12), (2.42, 0.20), (1.90, 0.20), (1.86, 0.12), (1.86, -0.12)]
        for u0, u1 in ((-0.215, -0.145), (0.105, 0.175)): p.beam(at(s * 0.269, (u0 + u1) / 2, 1.85), at(s * 0.269, (u0 + u1) / 2, 2.47), 0.012, u1 - u0, IRON, bevel=0.003)
        for f in (1.90, 2.42): p.beam(at(s * 0.271, -0.215, f), at(s * 0.271, 0.185, f), 0.060, 0.015, IRON, up=(1, 0, 0), bevel=0.003); [p.stud(at(s * 0.279, u, f), (s, 0, 0), 0.016) for u in (-0.18, -0.02, 0.14)]
        # a beacon in gilt iron, the mark of the men who hold the castle
        T = [(2.09, -0.125), (2.23, -0.125), (2.215, -0.06), (2.205, 0.0), (2.235, 0.0), (2.235, 0.035), (2.085, 0.035), (2.085, 0.0), (2.115, 0.0), (2.105, -0.06)]; p.plate([at(s * 0.262, u, f) for f, u in T], (s, 0, 0), 0.010, GILT, bevel=0.002)
        flame = [(2.125, 0.045), (2.195, 0.045), (2.205, 0.07), (2.16, 0.10), (2.115, 0.07)]; p.plate([at(s * 0.262, u, f) for f, u in flame], (s, 0, 0), 0.010, GILT, bevel=0.002)
    # The top is open in the middle, so that a bolt can be laid in from above.
    p.beam(at(-0.27, -0.255, 2.16), at(0.27, -0.255, 2.16), 0.46, 0.09, bevel=0.018)
    for s in (-1, 1):
        p.beam(at(s * 0.175, 0.31, 1.94), at(s * 0.175, 0.31, 2.27), 0.19, 0.11, bevel=0.018)
        for f in (2.01, 2.20): p.beam(at(s * 0.085, 0.371, f), at(s * 0.265, 0.371, f), 0.05, 0.012, IRON, bevel=0.003); p.rod([at(s * 0.205, -0.32, f), at(s * 0.205, 0.40, f)], 0.014, 10); p.lathe(at(s * 0.205, 0.377, f), (0, 0, 1), [(0, 0.028), (0.02, 0.028), (0.022, 0.02)], 6)
    # foresight: a ring on a stem, and the notch at the tail
    p.rod([at(-0.13, 0.36, 2.10), at(-0.12, 0.44, 2.10), at(0, 0.47, 2.10)], 0.011, 8); p.rod([at(0.055 * math.cos(t), 0.525 + 0.055 * math.sin(t), 2.10) for t in np.linspace(0, math.tau, 24)], 0.008, 8, caps=False)
    for s in (-1, 1): p.rod([at(s * 0.10, 0.16, -1.46), at(s * 0.045, 0.40, -1.46), at(s * 0.03, 0.47, -1.46)], [0.012, 0.010, 0.006], 8)
    p.rod([at(-0.075, 0.27, -1.46), at(0.075, 0.27, -1.46)], 0.008, 8)

    # the bow: an oak and horn limb between steel leaves, bound with sinew and ironed at the tip
    for s in (1, -1):
        W = weights(s); n = 34; X = np.linspace(ARM[0][0], ARM[-1][0], n); F = np.interp(X, *zip(*ARM)); 
        for _ in range(3): F[1:-1] = (F[:-2] + 2 * F[1:-1] + F[2:]) / 4
        norm = []
        for i in range(n): d = np.array([X[min(i + 1, n - 1)] - X[max(i - 1, 0)], F[min(i + 1, n - 1)] - F[max(i - 1, 0)]]); d /= np.hypot(*d); norm.append((-d[1], d[0]))
        run = (X - X[0]) / (X[-1] - X[0]); deep = 0.066 - 0.036 * run; high = 0.098 - 0.052 * run
        def leaf(first, last, off, thick, tall, mat, tone=None):      # a strip of the limb, off ahead of the middle line
            m = bmesh.new(); rings = []
            for i in range(first, last):
                end = 0.45 if mat == STEEL and i == last - 1 else 1.; o = off(run[i]); t = thick(run[i]) / 2; h = tall(run[i]) * end; c = 0.35 * min(t, h); ring = []
                for a, b in ((-t, -h + c), (-t + c, -h), (t - c, -h), (t, -h + c), (t, h - c), (t - c, h), (-t + c, h), (-t, h - c)): ring.append(m.verts.new(at(s * (X[i] + norm[i][0] * (o + a)), STRING_U + b, F[i] + norm[i][1] * (o + a))))
                rings.append(ring)
            for r, q in zip(rings, rings[1:]):
                for i in range(8): f = m.faces.new((r[i], r[(i + 1) % 8], q[(i + 1) % 8], q[i])); f.smooth = i % 2 == 1
            m.faces.new(rings[0]); m.faces.new(rings[-1]); bmesh.ops.recalc_face_normals(m, faces=m.faces); m.normal_update(); p.add(m, (s, 0.12, 0), mat, W, tone=tone)
        leaf(0, n, lambda r: 0, lambda r: 0.105 - 0.055 * r, lambda r: 0.092 - 0.050 * r, OAK)
        leaf(0, n - 2, lambda r: 0.0525 - 0.0275 * r + 0.009, lambda r: 0.016, lambda r: 0.074 - 0.040 * r, STEEL)
        for k, stop in enumerate((n - 5, 21, 14, 8)): leaf(0, stop, lambda r, k=k: -(0.0525 - 0.0275 * r) - 0.008 - 0.0165 * k, lambda r: 0.0155, lambda r, k=k: 0.080 - 0.042 * r - 0.004 * k, STEEL)
        for x in (0.42, 0.72, 1.02, 1.36, 1.70, 2.02):      # clips over the leaves, and sinew between them
            i = int(np.argmin(abs(X - x))); r = run[i]; back = 0.0525 - 0.0275 * r + 0.018; steps = sum(X[i] < X[stop - 1] for stop in (n - 5, 21, 14, 8)); lead = -(0.0525 - 0.0275 * r) - 0.016 - 0.0165 * max(0, steps - 1); h = 0.092 - 0.050 * r + 0.006; d = Vector((s * norm[i][1], norm[i][0], 0)).normalized() if True else None
            tangent = Vector((s * norm[i][1], norm[i][0], 0)); P = lambda o, b, w: at(s * (X[i] + norm[i][0] * o), STRING_U + b, F[i] + norm[i][1] * o) + tangent * w
            m = bmesh.new(); R = []
            for w in (-0.026, 0.026): R.append([m.verts.new(P(o, b, w)) for o, b in ((lead - 0.006, -h), (back + 0.006, -h), (back + 0.006, h), (lead - 0.006, h))])
            for k in range(4): m.faces.new((R[0][k], R[0][(k + 1) % 4], R[1][(k + 1) % 4], R[1][k]))
            m.faces.new(R[0][::-1]); m.faces.new(R[1]); bmesh.ops.recalc_face_normals(m, faces=m.faces); bmesh.ops.bevel(m, geom=m.edges[:], offset=0.005, segments=1, affect='EDGES'); m.normal_update(); p.add(m, (0, 0, 1), IRON, W)
            p.stud(P(back + 0.006, 0, 0), at(s * norm[i][0], 0, norm[i][1]), 0.014, W)
        for x in (0.88, 1.20, 1.54, 1.88, 2.14):
            for k in range(6):
                i = np.interp(x + (k - 2.5) * 0.016, X, np.arange(n)); j = int(i); g = i - j; cx, cf = X[j] + g * (X[j + 1] - X[j]), F[j] + g * (F[j + 1] - F[j]); r = float(np.interp(cx, X, run)); a, b = 0.030 + 0.034 * (1 - r) + 0.010, 0.092 - 0.050 * r + 0.003; N = norm[j]; o = 0.0 if x > 1.8 else -0.010
                p.rod([at(s * (cx + N[0] * (o + a * math.cos(t) * (1.0 if abs(math.cos(t)) < 0.7 else 1.0))), STRING_U + b * math.copysign(min(1, abs(math.sin(t)) * 1.25), math.sin(t)), cf + N[1] * (o + a * math.copysign(min(1, abs(math.cos(t)) * 1.2), math.cos(t)))) for t in np.linspace(0, math.tau, 17)], 0.0085, 6, ROPE, W, caps=False)
        # the iron horn at the tip, with the string's eye over it
        p.rod([at(s * 2.26, STRING_U, 1.425), at(s * 2.36, STRING_U, 1.35), at(s * 2.45, STRING_U, 1.335), at(s * 2.52, STRING_U, 1.375)], [0.050, 0.046, 0.030, 0.012], 12, IRON, ARM_L + 3 if s > 0 else ARM_R + 3)
        J = STRING_L if s > 0 else STRING_R; tip = at(s * TIP[0], STRING_U, TIP[1]); claw = at(0, STRING_U, SLACK)
        N = 40; p.rod([tip.lerp(claw, k / N) for k in range(N + 1)], [0.030 if k < 5 or k > N - 5 else 0.021 for k in range(N + 1)], 10, ROPE, J, lobes=3, twist=20)
        p.rod([tip + Vector((0.055 * math.cos(t), 0.0, 0.055 * math.sin(t))) for t in np.linspace(0, math.tau, 18)], 0.019, 8, ROPE, ARM_L + 3 if s > 0 else ARM_R + 3, caps=False)

    # the claw that holds the string, sliding between the rails
    p.beam(at(0, 0.115, SLACK - 0.30), at(0, 0.115, SLACK - 0.02), 0.076, 0.085, IRON, bevel=0.008, joint=SLIDE)
    for s in (-1, 1): p.plate([at(s * 0.027 - 0.009, u, SLACK + f) for f, u in ((-0.20, 0.15), (-0.06, 0.15), (-0.045, 0.19), (0.03, 0.225), (0.045, 0.25), (-0.03, 0.262), (-0.11, 0.24))], (1, 0, 0), 0.018, STEEL, SLIDE, bevel=0.003)
    p.rod([at(-LINE - 0.025, 0.02, SLACK - 0.17), at(LINE + 0.025, 0.02, SLACK - 0.17)], 0.016, 10, IRON, SLIDE); p.beam(at(0, 0.05, SLACK - 0.17), at(0, 0.10, SLACK - 0.17), 0.05, 0.05, IRON, up=(1, 0, 0), joint=SLIDE, bevel=0.004)

    # the windlass: a drum between two great spoked wheels, with a ratchet to hold it
    u, f = AXLE; c = at(0, u, f)
    for s in (-1, 1): p.beam(at(s * 0.205, -0.02, -2.36), at(s * 0.205, -0.02, -1.62), 0.065, 0.30, bevel=0.014); p.lathe(at(s * 0.236, u, f), (s, 0, 0), [(0, 0.10), (0.014, 0.10), (0.02, 0.09), (0.02, 0.05)], 20)
    p.rod([at(-0.66, u, f), at(0.66, u, f)], 0.034, 14, IRON, WHEEL)
    for s in (-1, 1):
        x = s * 0.56; p.lathe(at(x - 0.06, u, f), (1, 0, 0), [(0, 0.06), (0, 0.13), (0.012, 0.14), (0.108, 0.14), (0.12, 0.13), (0.12, 0.06)], 20, OAK, WHEEL)
        for d in (-0.05, 0.05): p.lathe(at(x + d - 0.011, u, f), (1, 0, 0), [(0, 0.139), (0.002, 0.147), (0.020, 0.147), (0.022, 0.139)], 24, IRON, WHEEL)
        for k in range(8):
            a = k * math.tau / 8 + (0.2 if s > 0 else 0.59); q = lambda r: at(x, u + r * math.sin(a), f + r * math.cos(a)); p.rod([q(0.10), q(0.30), q(0.46), q(0.50), q(0.62), q(0.70), q(0.72)], [0.030, 0.026, 0.023, 0.020, 0.025, 0.022, 0.010], 10, OAK, WHEEL)
        for ring, w in ((0.44, 0.05),):      # a bent rim in eight felloes
            for k in range(8):
                pts = [at(x, u + ring * math.sin(t), f + ring * math.cos(t)) for t in np.linspace(k * math.tau / 8 + 0.004, (k + 1) * math.tau / 8 - 0.004, 7)]
                for a, b in zip(pts, pts[1:]): p.beam(a, b, w, 0.052, OAK, up=(1, 0, 0), bevel=0.006, joint=WHEEL, wear=False)
        gear = [];
        if s > 0:
            for k in range(24): a = k * math.tau / 24; gear += [at(0.262, u + 0.175 * math.sin(a), f + 0.175 * math.cos(a)), at(0.262, u + 0.135 * math.sin(a + 0.04), f + 0.135 * math.cos(a + 0.04))]
            p.plate(gear, (1, 0, 0), 0.026, IRON, WHEEL, bevel=0); p.rod([at(0.275, 0.115, -1.72), at(0.275, 0.085, -1.80), at(0.275, 0.055, -1.885)], [0.016, 0.018, 0.008], 8); p.stud(at(0.29, 0.115, -1.72), (1, 0, 0), 0.022)
    p.rod([at(-0.17, u, f), at(0.17, u, f)], DRUM - 0.016, 18, OAK, WHEEL)
    for side in (-1, 1):
        for k in range(4): p.lathe(at(side * (LINE - 0.045 + 0.030 * k) - 0.015, u, f), (1, 0, 0), [(0, DRUM - 0.014), (0.006, DRUM + 0.010), (0.015, DRUM + 0.014), (0.024, DRUM + 0.010), (0.030, DRUM - 0.014)], 20, ROPE, WHEEL)
        a, b = at(side * LINE, 0.02, SLACK - 0.17), at(side * LINE, u + DRUM, f); p.rod([a.lerp(b, k / 60) for k in range(61)], 0.0145, 8, ROPE, LINE_L if side > 0 else LINE_R, lobes=3, twist=28)
    # tail: the tiller the captain leans on, and the trigger bar
    for s in (-1, 1):
        p.rod([at(s * 0.10, -0.11, -2.28), at(s * 0.16, -0.12, -2.50), at(s * 0.30, -0.13, -2.62), at(s * 0.44, -0.13, -2.64)], [0.026, 0.025, 0.024, 0.022], 12, IRON); p.rod([at(s * 0.30, -0.13, -2.62), at(s * 0.46, -0.13, -2.642)], 0.031, 12, LEATHER)
    p.rod([at(0, -0.17, -0.98), at(0, -0.30, -1.06), at(0, -0.33, -1.35), at(0, -0.31, -1.62)], [0.018, 0.017, 0.015, 0.017], 10, IRON, TRIGGER); p.lathe(at(-0.045, -0.19, -0.98), (1, 0, 0), [(0, 0.035), (0.09, 0.035)], 14)
    return p


# ---------------------------------------------------------------- to Blender, and out again
def finish(part):
    me = bpy.data.meshes.new(part.name); part.bm.to_mesh(me); part.bm.free(); o = bpy.data.objects.new(part.name, me); bpy.context.collection.objects.link(o); return o


def shader(mat, kind):
    """What each stuff looks like, for the bake: colour, height, roughness and metal from the grain layer and the shape of the piece."""
    mat.use_nodes = True; T = mat.node_tree; T.nodes.clear(); N = lambda t, **k: _set(T.nodes.new('ShaderNode' + t), k); L = lambda a, b: T.links.new(a, b)
    grain = N('UVMap', uv_map='Grain'); tone = N('Attribute', attribute_name='tone'); geo = N('NewGeometry'); pos = N('TexCoord')
    def math_(op, a, b=0., c=None):
        n = N('Math', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L(v, n.inputs[i])
        return n.outputs[0]
    def noise(sx, sy, detail=5, rough=.6, warp=0., source=None):
        m = N('Mapping'); m.inputs['Scale'].default_value = (sx, sy, sx); L(source or grain.outputs['UV'], m.inputs['Vector']); t = N('TexNoise', noise_dimensions='3D'); L(m.outputs[0], t.inputs['Vector']); t.inputs['Scale'].default_value = 1; t.inputs['Detail'].default_value = detail; t.inputs['Roughness'].default_value = rough; t.inputs['Distortion'].default_value = warp; return t.outputs[0]
    def ramp(v, *stops):
        r = N('ValToRGB'); e = r.color_ramp.elements
        while len(e) < len(stops): e.new(0.5)
        for x, (p, c) in zip(e, stops): x.position = p; x.color = (*c, 1) if hasattr(c, '__len__') else (c, c, c, 1)
        L(v, r.inputs[0]); return r.outputs[0]
    def mix(f, a, b, how='MIX'):
        m = N('MixRGB', blend_type=how); 
        for i, v in enumerate((f, a, b)):
            if isinstance(v, (int, float)): m.inputs[i].default_value = v if i == 0 else (v, v, v, 1)
            elif isinstance(v, tuple): m.inputs[i].default_value = (*v, 1)
            else: L(v, m.inputs[i])
        return m.outputs[0]
    # worn edges: where the rounded normal leaves the true one; grime: where little sky is seen
    bev = N('Bevel', samples=6); bev.inputs['Radius'].default_value = 0.010 if kind != OAK else 0.022; dot = N('VectorMath', operation='DOT_PRODUCT'); L(bev.outputs[0], dot.inputs[0]); L(geo.outputs['True Normal'], dot.inputs[1]); edge = ramp(dot.outputs['Value'], (0.80, 1.), (0.985, 0.))
    ao = N('AmbientOcclusion', samples=8); ao.inputs['Distance'].default_value = 0.22; dirt = ramp(ao.outputs['AO'], (0.25, 1.), (0.85, 0.)); patch = noise(3.1, 3.1, 6, .62, source=pos.outputs['Object']); spots = noise(38, 38, 4, .7, source=pos.outputs['Object'])
    seen = mix(0.55, 1., ao.outputs['AO'], 'MULTIPLY')
    if kind == OAK:
        fibre = noise(4.2, 120, 8, .68, .35); rings = noise(0.9, 17, 3, .5, 1.1); crack = noise(1.5, 42, 3, .55, .6); split = ramp(crack, (0.30, 1.), (0.375, 0.)); long = noise(0.35, 0.35, 3)
        base = mix(ramp(rings, (0.32, 0.), (0.68, 1.)), (0.088, 0.050, 0.026), (0.200, 0.122, 0.066)); base = mix(ramp(fibre, (0.30, 0.), (0.72, 1.)), mix(1., base, (0.55, 0.50, 0.46), 'MULTIPLY'), base)
        weather = math_('MULTIPLY', ramp(patch, (0.42, 0.), (0.70, 1.)), 0.72); base = mix(weather, base, mix(ramp(fibre, (0.3, 0.), (0.7, 1.)), (0.075, 0.066, 0.056), (0.275, 0.240, 0.195)))
        base = mix(1., base, ramp(tone.outputs['Fac'], (0., (0.55, 0.54, 0.55)), (0.5, (0.95, 0.94, 0.92)), (1., (1.42, 1.34, 1.20))), 'MULTIPLY'); base = mix(math_('MULTIPLY', edge, 0.55), base, (0.30, 0.185, 0.095)); base = mix(math_('MULTIPLY', split, 0.9), base, (0.018, 0.010, 0.006)); base = mix(math_('MULTIPLY', dirt, 0.72), base, (0.022, 0.014, 0.009))
        height = math_('SUBTRACT', math_('ADD', math_('MULTIPLY', fibre, 0.45), math_('MULTIPLY', rings, 0.35)), math_('MULTIPLY', split, 0.9)); deep = 0.0045; rough = math_('SUBTRACT', math_('ADD', 0.70, math_('MULTIPLY', fibre, 0.18)), math_('MULTIPLY', edge, 0.14)); metal = 0.
    elif kind in (IRON, STEEL, GILT):
        hammer = N('TexVoronoi', feature='SMOOTH_F1'); hammer.inputs['Scale'].default_value = 46 if kind != STEEL else 70; L(pos.outputs['Object'], hammer.inputs['Vector']); draw_ = noise(5, 160, 3, .5)
        dark, light = {IRON: ((0.030, 0.029, 0.030), (0.105, 0.100, 0.098)), STEEL: ((0.115, 0.112, 0.110), (0.33, 0.325, 0.32)), GILT: ((0.30, 0.155, 0.035), (0.76, 0.47, 0.14))}[kind]
        base = mix(ramp(patch, (0.3, 0.), (0.7, 1.)), dark, light); rust = math_('MULTIPLY', ramp(math_('ADD', math_('MULTIPLY', spots, 0.55), math_('ADD', math_('MULTIPLY', patch, 0.45), math_('MULTIPLY', dirt, 0.18))), (0.50, 0.), (0.66, 1.)), {IRON: 0.85, STEEL: 0.62, GILT: 0.25}[kind])
        base = mix(rust, base, mix(spots, (0.050, 0.019, 0.008), (0.185, 0.072, 0.026))); base = mix(math_('MULTIPLY', edge, 0.8), base, tuple(min(1., v * 1.9 + 0.06) for v in light)); base = mix(math_('MULTIPLY', dirt, 0.6), base, (0.012, 0.010, 0.009))
        height = math_('ADD', math_('MULTIPLY', hammer.outputs['Distance'], 0.6), math_('ADD', math_('MULTIPLY', math_('MULTIPLY', rust, spots), 0.55), math_('MULTIPLY', draw_, 0.12))); deep = 0.0024
        rough = math_('SUBTRACT', math_('ADD', {IRON: 0.50, STEEL: 0.34, GILT: 0.36}[kind], math_('ADD', math_('MULTIPLY', rust, 0.40), math_('MULTIPLY', spots, 0.10))), math_('MULTIPLY', edge, 0.16)); metal = math_('SUBTRACT', 1., math_('MULTIPLY', rust, 0.85))
    elif kind == ROPE:
        fibre = noise(70, 30, 4, .6, .8); base = mix(fibre, (0.115, 0.075, 0.038), (0.40, 0.30, 0.175)); base = mix(math_('MULTIPLY', dirt, 0.8), base, (0.035, 0.022, 0.012)); base = mix(math_('MULTIPLY', ramp(patch, (0.45, 0.), (0.7, 1.)), 0.6), base, (0.075, 0.050, 0.030)); height = fibre; deep = 0.003; rough = 0.88; metal = 0.
    else:
        pore = noise(60, 60, 5, .7); base = mix(pore, (0.030, 0.013, 0.007), (0.135, 0.062, 0.030)); base = mix(math_('MULTIPLY', edge, 0.6), base, (0.27, 0.15, 0.08)); base = mix(math_('MULTIPLY', dirt, 0.6), base, (0.012, 0.007, 0.004)); height = pore; deep = 0.002; rough = math_('SUBTRACT', 0.66, math_('MULTIPLY', edge, 0.15)); metal = 0.
    bump = N('Bump'); bump.inputs['Distance'].default_value = deep; bump.inputs['Strength'].default_value = 1.; L(height, bump.inputs['Height']); L(bev.outputs[0], bump.inputs['Normal'])
    b = N('BsdfPrincipled'); L(base, b.inputs['Base Color']); L(bump.outputs[0], b.inputs['Normal'])
    for key, v in (('Roughness', rough), ('Metallic', metal)):
        if isinstance(v, float): b.inputs[key].default_value = v
        else: L(v, b.inputs[key])
    out = N('OutputMaterial'); L(b.outputs[0], out.inputs[0]); e = N('Emission'); c = N('CombineColor'); L(seen, c.inputs[0]); 
    for i, v in ((1, rough), (2, metal)):
        if isinstance(v, float): c.inputs[i].default_value = v
        else: L(v, c.inputs[i])
    return dict(tree=T, out=out, bsdf=b, emit=e, colour=base, orm=c.outputs[0])


def _set(n, k):
    for a, v in k.items(): setattr(n, a, v)
    return n


def unwrap(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects: o.data.uv_layers.new(name='Atlas'); o.data.uv_layers['Atlas'].active = True; o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0.0008, area_weight=0.3, correct_aspect=False, scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=0.0009, rotate=True, shape_method='AABB'); bpy.ops.object.mode_set(mode='OBJECT')
    for o in objects:
        if len(o.data.uv_layers) != 2: raise RuntimeError('layers')


def bake(objects, mats, folder):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = 4 if DRAFT else 6; s.render.bake.margin = 6; s.render.bake.use_clear = True; s.cycles.use_denoising = False; out = {}
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in objects]; bpy.context.view_layer.objects.active = objects[0]
    for name in ('BaseColor', 'ORM', 'Normal'):
        img = bpy.data.images.new('T_Scorpion_' + name, SIZE, SIZE, float_buffer=False); img.colorspace_settings.name = 'sRGB' if name == 'BaseColor' else 'Non-Color'
        for m in mats:
            T = m['tree']; n = m.get('node') or T.nodes.new('ShaderNodeTexImage'); m['node'] = n; n.image = img; T.nodes.active = n
            if name == 'Normal': T.links.new(m['bsdf'].outputs[0], m['out'].inputs[0])
            else: T.links.new(m['colour' if name == 'BaseColor' else 'orm'], m['emit'].inputs[0]); T.links.new(m['emit'].outputs[0], m['out'].inputs[0])
        bpy.ops.object.bake(type='NORMAL' if name == 'Normal' else 'EMIT', **(dict(normal_space='TANGENT') if name == 'Normal' else {}))
        img.filepath_raw = str(folder / f'T_Scorpion_{name}.png'); img.file_format = 'PNG'; img.save(); out[name] = img; print('baked', name, flush=True)
    return out


def export(o, path, share):
    c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c)
    if share < 1: d = c.modifiers.new('d', 'DECIMATE'); d.ratio = share; d.use_collapse_triangulate = True
    ev = c.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); me.calc_loop_triangles(); n = len(me.loops)
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); vi = np.empty(n, int); me.loops.foreach_get('vertex_index', vi); no = np.empty(n * 3); me.corner_normals.foreach_get('vector', no); no = no.reshape(-1, 3); uv = np.empty(n * 2); me.uv_layers['Atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).copy(); uv[:, 1] = 1 - uv[:, 1]
    W = np.stack([np.array([a.value for a in me.attributes[f'j{i}'].data]) for i in range(JOINTS)], 1); W = np.maximum(W, 0); W[W.sum(1) < 1e-4, 0] = 1; top = np.argsort(-W, 1)[:, :4]; tw = np.take_along_axis(W, top, 1); tw /= tw.sum(1, keepdims=True); top[tw < 1e-4] = 0
    v = np.hstack([co[vi][:, [0, 2, 1]] * [1, 1, -1], no[:, [0, 2, 1]] * [1, 1, -1], uv, top[vi], tw[vi], np.ones((n, 1))]).astype('<f4'); t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', t); t = t.reshape(-1, 3)
    key, back = np.unique(np.round(v, 5), axis=0, return_inverse=True); back = back.reshape(-1); t = back[t]; a, b, d = (key[t[:, i], :3] for i in range(3)); t = t[np.linalg.norm(np.cross(b - a, d - a), axis=1) > 1e-9]; key = key.astype('<f4'); ln = np.linalg.norm(key[:, 3:6], axis=1, keepdims=True); key[:, 3:6] = np.where(ln > 1e-3, key[:, 3:6] / np.maximum(ln, 1e-6), [0, 1, 0])
    assert np.isfinite(key).all() and t.max() < len(key); path.write_bytes(b'SMSH' + struct.pack('<II', len(key), t.size) + key.tobytes() + t.astype('<u4').tobytes()); ev.to_mesh_clear(); bpy.data.objects.remove(c); print(f'{path.name}: {len(t)} triangles, {len(key)} vertices', flush=True)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); kinds = ('Oak', 'Iron', 'Rope', 'Steel', 'Gilt', 'Leather'); mats = [bpy.data.materials.new(k) for k in kinds]; made = [shader(m, i) for i, m in enumerate(mats)]; single = Part('scorpion_bolt'); bolt(single, (0, 0, 0), at(0, 0, 1)); objects = [finish(p) for p in (base(), yoke(), stock(), single)]
    for o in objects: [o.data.materials.append(m) for m in mats]
    return objects, made


def main():
    if '--rig' in sys.argv: (ROOT / 'Content/StrandData/scorpion.sanim').write_bytes(bank(rig())); return
    if '--burnt' in sys.argv: char(); return
    objects, made = build(); data = ROOT / 'Content/StrandData'; rows = rig()
    unwrap(objects)
    for o in objects:
        for lod, share in enumerate((1., .34, .10)): export(o, data / f'{o.name}_lod{lod}.smesh', share)
    (data / 'scorpion.sanim').write_bytes(bank(rows))
    scratch = Path('/tmp/sc'); scratch.mkdir(exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=str(scratch / 'scorpion.blend'))
    bake(objects, made, scratch)
    from PIL import Image
    for k in ('BaseColor', 'Normal', 'ORM'):
        im = Image.open(scratch / f'T_Scorpion_{k}.png').convert('RGB')
        if k == 'Normal': a = np.asarray(im).copy(); a[..., 1] = 255 - a[..., 1]; im = Image.fromarray(a)      # Unreal's normal maps point the other way in green
        im.save(ROOT / f'Art/Textures/T_Scorpion_{k}.jpg', quality=93, subsampling=0)
    char()


if __name__ == '__main__': main()
