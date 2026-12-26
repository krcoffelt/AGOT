"""The distant crowd, made of the same armour, clothes, shields and faces as the soldiers near by.

  python crowd.py              meshes and textures of both armies, about two minutes; run lighter.py first

KIND_crowdL_V.smesh is detail level L (0 to 3) of armour set V. Everything a level needs is in one 2048 pixel texture,
T_ARMYCrowd: the clothes top left, metal and leather top right, bottom left the 24 faces in cells of 256 x 128, and
bottom right a picture of each whole man, front and back, for level 2. A mesh of level 0 or 1 points at the first face;
the material moves on to the soldier's own.

KIND_bareL_V.smesh is the same man without a shield, his weapon in both hands. python crowd.py bare makes only those, in seconds;
run tools/battle/soldier_stow.py first.

KIND_crowd4_V and KIND_bare4_V stand between levels 1 and 2, from 26 to 46 m, where a man is one to two hundred pixels high at 4K.
KIND_crowd5_0 and KIND_bare5_0 follow level 3 from 260 m on, where he is twenty. python crowd.py between makes only those, from the
same parts and with the same textures.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'battle')]
import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.spatial import ConvexHull
import lighter as LT
from soldier_stow import longsword
from smesh import KINDS, DATA, JOINT, N, P, UV, WEIGHT, merge, read, write

ART = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Art', 'Textures')
CLOTHES, METAL, FACE = ((0, 0), (.5, .5)), ((.5, 0), (.5, .5)), ((0, .5), (.125, .0625))      # corner and size in the texture
HEAD = 'head_00'      # his skull stands in for all of them; from 20 m on only the texture tells them apart
# level 1: triangles for head, clothes, armour, hands and weapon, shield; and the smallest piece kept, in metres
NEARER, NEARER_SMALLEST = (420, 560, 1100, 560, 150), .055
# level 2: one skin round the whole man, and the long things he carries
SKIN, CARRIED = 460, 50
BETWEEN, BETWEEN_SMALLEST = (130, 420, 700, 480, 70), .07      # level 4, as level 1
VANISHING = 70      # level 5: the skin beyond 260 m
SKINS = (2, 3, 5)      # the levels that are one skin instead of the near model's parts
FARTHEST = 120      # the same skin beyond 146 m, where a man is a few dozen pixels high


def moved(v, to):
    v = v.copy()
    v[:, UV] = np.array(to[0]) + v[:, UV] * to[1]
    return v


def parts(kind, variant, bare=False):
    """(vertices, triangles, place in the texture) of the near model's five parts."""
    if bare: return [(HEAD, FACE), (f'{kind}_tunic', CLOTHES), (f'{kind}_armour{variant}', METAL), (f'{kind}_hands', METAL), (f'{kind}_held', METAL)]
    shield = os.path.isfile(os.path.join(DATA, f'{kind}_tunic.smesh'))
    out = [(HEAD, FACE), (f'{kind}_tunic' if shield else f'{kind}_coat', CLOTHES), (f'{kind}_armour{variant}', METAL), (f'{kind}_kit', METAL)]
    return out + ([(f'{kind}_board{variant}', CLOTHES)] if shield else [])


def bare(v, f):
    """The head without hair cards, teeth or lashes."""
    uv = v[f][:, :, UV].mean(1)
    keep = (uv[:, 0] < .625) | (uv[:, 0] < .875) & (uv[:, 1] < .3125)
    used, g = np.unique(f[keep], return_inverse=True)
    return v[used], g.reshape(-1, 3)


def simplified(name, budget, smallest, least=4):
    LT.SMALLEST, LT.LINKS, LT.LEAST = smallest, 0, least
    v, f = read(name)
    if name == HEAD: v, f = bare(v, f)
    return LT.lighter(v, f, budget)


def pieces(v, f):
    """Which connected piece each triangle belongs to."""
    same, back = np.unique(np.round(v[:, P], 5), axis=0, return_inverse=True)
    g = back.ravel()[f]
    link = LT.sp.coo_matrix((np.ones(2 * len(g)), (np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]])), (len(same),) * 2)
    return LT.sp.csgraph.connected_components(link, False)[1][g[:, 0]]


def mittens(v, f):
    """The fingers, which the decimator leaves as they are, as plain wedges, and no straps inside the shield."""
    piece, out = pieces(v, f), []
    for i in np.unique(piece):
        g = f[piece == i]
        used = np.unique(g)
        size = np.ptp(v[used][:, P], 0).max()
        if len(g) <= 24: out.append((v[used], np.searchsorted(used, g)))
        if len(g) <= 24 or size > .45 and len(g) > 300: continue
        if size > .16:
            out.append((v[used], np.searchsorted(used, g)))
            continue
        points = v[used][:, P]
        c = points.mean(0)
        axes = np.linalg.svd(points - c, full_matrices=False)[2]
        q = (points - c) @ axes.T
        lo, hi = q.min(0), q.max(0)
        box = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)])
        box = (lo + (hi - lo) * (.08 + .84 * box)) @ axes + c
        t = ConvexHull(box).simplices
        way = np.cross(box[t[:, 1]] - box[t[:, 0]], box[t[:, 2]] - box[t[:, 0]])
        turned = (way * (box[t].mean(1) - c)).sum(1) < 0
        t[turned] = t[turned][:, ::-1]
        w = v[used][LT.cKDTree(points).query(box)[1]].copy()
        w[:, P] = box
        w[:, N] = (box - c) / np.linalg.norm(box - c, axis=1, keepdims=True).clip(1e-9)
        out.append((w, t))
    return merge(*out)


def welded(v, f, joints):
    """One vertex where several say nearly the same. Every vertex is moved by its bones, so far off they cost more than triangles.
    Each keeps only its strongest few joints, because the shader reads the others from memory too."""
    weak = np.argsort(np.argsort(-v[:, WEIGHT], 1), 1) >= joints
    v = v.copy()
    v[:, WEIGHT] = np.where(weak, 0, v[:, WEIGHT])
    v[:, WEIGHT] /= v[:, WEIGHT].sum(1, keepdims=True)
    key = np.c_[np.round(v[:, P], 4), np.round(v[:, UV] * 300), np.round(v[:, N] * 1.2), v[:, JOINT][:, :1]]
    _, first, again = np.unique(key, axis=0, return_index=True, return_inverse=True)
    again = again.ravel()
    mean = np.zeros((len(first), 3))
    np.add.at(mean, again, v[:, N])
    out = v[first].copy()
    out[:, N] = mean / np.linalg.norm(mean, axis=1, keepdims=True).clip(1e-6)
    return out, again[f]


def carried(kind, variant, budget=90, held=CARRIED):
    """The blade, shaft or bow and the shield, without hands, belts and scabbards."""
    out = []
    for name, to in parts(kind, variant)[3:]:
        if name.endswith('_kit'):
            LT.SMALLEST, LT.LINKS, LT.LEAST = .45, 0, 4
            v, f = read(name)
            if '_archer' not in kind: f = f[v[f][:, :, 0].max(1) < -.3]      # the left hand holds the shield's straps, too small to see
            v, f = LT.lighter(v, f, held)
        else:
            v, f = simplified(name, budget, .3)
        out.append((moved(v, to), f))
    return out


def paint(p, t, n, lay, cell, tree, real, sheets):
    """Colours the skin's cell with what the real surface looks like at each place."""
    x0, y0, w, h = cell
    order = np.argsort(np.abs(p[t][:, :, 2].mean(1)))      # what is in front is painted last
    who = np.full((h, w), -1)
    spot, side = np.zeros((h, w, 3)), np.zeros((h, w, 3))
    for i in order:
        a = lay[i] - (x0, y0)
        lo, hi = np.floor(a.min(0)).astype(int), np.ceil(a.max(0)).astype(int) + 1
        gx, gy = np.meshgrid(np.arange(max(lo[0], 0), min(hi[0], w)), np.arange(max(lo[1], 0), min(hi[1], h)))
        u, z = a[1] - a[0], a[2] - a[0]
        det = u[0] * z[1] - u[1] * z[0]
        if abs(det) < 1e-9: continue
        dx, dy = gx + .5 - a[0, 0], gy + .5 - a[0, 1]
        s, r = (dx * z[1] - dy * z[0]) / det, (dy * u[0] - dx * u[1]) / det
        inside = (s >= -.01) & (r >= -.01) & (s + r <= 1.01)
        k = np.stack([1 - s - r, s, r], -1)[inside]
        yy, xx = gy[inside], gx[inside]
        who[yy, xx], spot[yy, xx], side[yy, xx] = i, k @ p[t[i]], k @ n[t[i]]
    on = who >= 0
    d, i = tree.query(spot[on], k=12)
    best = i[np.arange(len(i)), (d / .02 + 1.5 * (1 - (real[i][:, :, N] * side[on][:, None]).sum(-1))).argmin(1)]
    at = (real[best][:, UV] * 2048).astype(int).clip(0, 2047)
    filled = distance_transform_edt(~on, return_distances=False, return_indices=True)
    for what, sheet in sheets.items():
        if what == 'Normal': continue      # the real normals belong to another surface; the skin's own shape has to do
        small = np.zeros((h, w, 3), np.uint8)
        small[on] = sheet[at[:, 1], at[:, 0]]
        sheet[y0:y0 + h, x0:x0 + w] = small[filled[0], filled[1]]


def wrap(v, f, target, cell, sheets=None):
    """One closed skin round everything: the far crowd has no triangles to spare for what lies underneath.
    What the real thing looks like is painted into the skin's own cell of the texture, seen from the front and the back."""
    me = bpy.data.meshes.new('man')
    me.from_pydata(v[:, P].tolist(), [], f.tolist())
    o = bpy.data.objects.new('man', me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('thick', 'SOLIDIFY')
    m.thickness, m.offset = .020, -1
    m = o.modifiers.new('skin', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', .015
    m = o.modifiers.new('soft', 'SMOOTH')
    m.iterations = 2
    o.modifiers.new('tri', 'TRIANGULATE')
    count = len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    m = o.modifiers.new('fewer', 'DECIMATE')
    m.ratio = target / count
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    e.calc_loop_triangles()
    p = np.array([x.co[:] for x in e.vertices])
    t = np.array([x.vertices[:] for x in e.loop_triangles])
    n = np.array([x.normal[:] for x in e.vertices])
    bpy.data.objects.remove(o)
    # many points of the real surface, each knowing its place in the big texture
    rng = np.random.default_rng(1)
    q = v[f]
    way = np.cross(q[:, 1, P] - q[:, 0, P], q[:, 2, P] - q[:, 0, P])
    size = np.linalg.norm(way, axis=1)
    pick = rng.choice(len(f), 260000, p=size / size.sum())
    mix = rng.dirichlet((1, 1, 1), len(pick)).astype(np.float32)
    real = np.einsum('kc,kcx->kx', mix, q[pick])
    tree = LT.cKDTree(real[:, P])
    # the skin's own layout: front in the left half of the cell, back in the right
    facing = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    back = facing[:, 2] < 0
    x0, y0, w, h = cell
    lay = np.stack([x0 + (p[t][:, :, 0] / 1.52 + .5 + back[:, None]) * w / 2, y0 + (1.96 - p[t][:, :, 1]) / 2.0 * h], -1)
    lay = np.clip(lay, (x0 + .5, y0 + .5), (x0 + w - .5, y0 + h - .5))
    if sheets: paint(p, t, n, lay, cell, tree, real, sheets)
    corner = t.ravel()
    near = LT.cKDTree(v[:, P]).query(p)[1]
    out = v[near][corner].copy()
    way = np.repeat(facing / np.linalg.norm(facing, axis=1, keepdims=True).clip(1e-12), 3, 0)
    out[:, P], out[:, N], out[:, UV] = p[corner], LT.lean(n[corner], way), lay.reshape(-1, 2) / 2048
    _, first, again = np.unique(np.c_[corner, np.repeat(back, 3), np.round(out[:, N] * 64)], axis=0, return_index=True, return_inverse=True)
    return out[first], again.ravel().reshape(-1, 3)


def level(kind, variant, number, sheets, without=False):
    meshes = []
    for i, (name, to) in enumerate(parts(kind, variant, without)):
        budget, smallest = (BETWEEN, BETWEEN_SMALLEST) if number == 4 else (NEARER, NEARER_SMALLEST)
        v, f = simplified(name, budget[i], .02 if name == HEAD else smallest) if number in (1, 4) else read(name + '_mid')
        if number == 4 and name.endswith(('_kit', '_hands')): v, f = mittens(v, f)
        if name == HEAD:
            v, f = bare(v, f)
            v[:, JOINT] = np.where(v[:, JOINT] >= 19, 4, v[:, JOINT])
        if number in SKINS and '_board' in name: continue
        if number in SKINS and name.endswith('_kit'):
            # The skin needs forearms and hands but no weapon or shield. The right arm stands in for the left one.
            q = v[f]
            arm = (q[:, :, 0].max(1) < -.24) & (q[:, :, 1].min(1) > .76) & (np.abs(q[:, :, 2]).max(1) < .085)
            right, g = v, f[arm]
            left = v.copy()
            left[:, [0, 3]] *= -1
            left[:, JOINT] = np.where((v[:, JOINT] >= 11) & (v[:, JOINT] <= 13), v[:, JOINT] - 6, v[:, JOINT])      # arm, forearm, hand
            v, f = merge((right, g), (left, g[:, ::-1]))
            # Without what no triangle uses: a mirrored left hand would lend its joints to the skin of the right one.
            used, g = np.unique(f, return_inverse=True)
            v, f = v[used], g.reshape(-1, 3)
        meshes.append((moved(v, to), f))
    if number not in SKINS: return merge(*meshes)
    place = KINDS.index(kind) % 3 * 3 + variant
    cell = (1024 + place % 3 * 341, 1024 + place // 3 * 341, 340, 340)
    if number == 3: return merge(wrap(*merge(*meshes), FARTHEST, cell), *carried(kind, variant, 16))
    if number == 5: return merge(wrap(*merge(*meshes), VANISHING, cell), *carried(kind, variant, 8, 14))
    return merge(wrap(*merge(*meshes), SKIN, cell, sheets), *carried(kind, variant))


def without_shield(kind):
    """Near the camera he is put together from his own parts. Farther away the skin and its picture never had a shield, so
    it is enough to leave out the painted boards, which are all that points at the clothes, and to give him the longer sword."""
    for variant in range(3):
        for number in (0, 1): write(f'{kind}_bare{number}_{variant}', *level(kind, variant, number, None, True))
    unshielded(kind, ('2_0', '2_1', '2_2', '3_0'))


def unshielded(kind, names):
    for name in names:
        v, f = read(f'{kind}_crowd{name}')
        f = f[(v[f][:, :, UV] >= .5).any(2).all(1)]
        used, g = np.unique(f, return_inverse=True)
        v = v[used].copy()
        if 'swordsman' in kind:
            held = (v[:, UV][:, 0] >= .5) & (v[:, UV][:, 1] < .5) & (v[:, JOINT][:, 0] == 13)
            v[held] = longsword(v[held])
        write(f'{kind}_bare{name}', v, g.reshape(-1, 3))


def between(kind):
    lone = '_archer' not in kind
    for variant in range(3):
        for what, without in (('crowd', False), ('bare', True))[:1 + lone]:
            v, f = welded(*level(kind, variant, 4, None, without), 2)
            write(f'{kind}_{what}4_{variant}', v, f)
            print(kind, what, 'armour', variant, len(f), 'triangles', len(v), 'vertices', flush=True)
    v, f = welded(*level(kind, 0, 5, None), 1)
    write(f'{kind}_crowd5_0', v, f)
    print(kind, 'farthest', len(f), 'triangles', len(v), 'vertices', flush=True)
    if lone: unshielded(kind, ('5_0',))


def textures(army):
    sheets = {}
    for what in ('BaseColor', 'Normal', 'ORM'):
        sheet = Image.new('RGB', (2048, 2048), (128, 128, 255) if what == 'Normal' else (128, 128, 0))
        for name, corner in ((army, (0, 0)), ('Close', (1024, 0))):
            sheet.paste(Image.open(os.path.join(ART, f'T_{name}_{what}.jpg')).convert('RGB').resize((1024, 1024), Image.BOX), corner)
        for i in range(24):
            face = Image.open(os.path.join(ART, f'T_Face{i:02d}_{what}.jpg')).convert('RGB').resize((256, 128), Image.BOX)
            if what == 'ORM': face = Image.merge('RGB', (*face.split()[:2], Image.new('L', face.size, 0)))      # hair cards are gone, and skin is no metal
            sheet.paste(face, (i % 4 * 256, 1024 + i // 4 * 128))
        sheets[what] = np.array(sheet)
    return sheets


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if 'bare' in sys.argv:
        for kind in KINDS:
            if '_archer' not in kind: without_shield(kind)
        sys.exit()
    if 'between' in sys.argv:
        for kind in KINDS: between(kind)
        sys.exit()
    for army in ('Wardens', 'Levy'):
        sheets = textures(army)
        for kind in KINDS:
            if not kind.startswith(army.lower()): continue
            for variant in range(3):
                sizes = []
                for number in (0, 1, 2):
                    v, f = level(kind, variant, number, sheets)
                    write(f'{kind}_crowd{number}_{variant}', v, f)
                    sizes.append(len(f))
                print(kind, 'armour', variant, 'triangles', *sizes, flush=True)
            write(f'{kind}_crowd3_0', *level(kind, 0, 3, sheets))
            if '_archer' not in kind: without_shield(kind)
            between(kind)
        for what, sheet in sheets.items(): Image.fromarray(sheet).save(os.path.join(ART, f'T_{army}Crowd_{what}.jpg'), quality=93, subsampling=0)
