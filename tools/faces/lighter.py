"""Lighter copies of the soldiers' clothes, weapons and armour, for the middle distance.

  python lighter.py            every part of all six kinds, about a minute

Run it again whenever one of the originals in Content/StrandData changes. NAME.smesh gives NAME_mid.smesh.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import bpy
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
from smesh import KINDS, DATA, JOINT, N, P, UV, WEIGHT, read, write

SMALLEST = .014      # metres; rivets and nail heads below this are left out
LEAST = 8            # triangles for any piece that is kept
LINKS = .036         # rings of a mail curtain and the like: eight triangles each, on top of the budget
TRIANGLES = dict(tunic=1700, coat=1900, kit=2600, armour0=4000, armour1=4000, armour2=4000, board0=420, board1=420, board2=420, board3=420)


def thin(p, g, uv, target):
    """One connected piece with fewer triangles: points, triangles, texture coordinates at each corner."""
    used, g = np.unique(g, return_inverse=True)
    p, g = p[used], g.reshape(-1, 3)
    if target >= len(g): return p, g, uv
    me = bpy.data.meshes.new('part')
    me.from_pydata(p.tolist(), [], g.tolist())
    me.uv_layers.new(name='uv').data.foreach_set('uv', uv.astype(np.float32).ravel())
    o = bpy.data.objects.new('part', me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('fewer', 'DECIMATE')
    m.ratio = target / len(g)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    e.calc_loop_triangles()
    q = np.array([x.co[:] for x in e.vertices]).reshape(-1, 3)
    t = np.array([x.vertices[:] for x in e.loop_triangles], int).reshape(-1, 3)
    loops = np.array([x.loops[:] for x in e.loop_triangles], int).reshape(-1, 3)
    out = np.empty(len(e.loops) * 2, np.float32)
    e.uv_layers[0].data.foreach_get('uv', out)
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    return q, t, out.reshape(-1, 2)[loops]


def ring(p, g, uv, middle):
    """A ring of mail as a flat square frame facing away from the body, or None when the piece is no ring."""
    used, i = np.unique(g, return_inverse=True)
    if len(used) != len(g) / 2: return None      # only a closed ring has twice as many triangles as points
    q, mean = p[used], uv.reshape(-1, 2).mean(0)
    c = q.mean(0)
    along, across, normal = np.linalg.svd(q - c, full_matrices=False)[2]
    if normal @ (c - middle) < 0: normal = -normal
    across = np.cross(normal, along)
    x, y = (q - c) @ along, (q - c) @ across
    turn = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]])
    outer = c + 1.15 * (turn[:, :1] * np.abs(x).max() * along + turn[:, 1:] * np.abs(y).max() * across)
    points = np.concatenate([outer, c + (outer - c) * .62])
    a, b = np.arange(4), (np.arange(4) + 1) % 4
    t = np.concatenate([np.c_[a, b, b + 4], np.c_[a, b + 4, a + 4]])
    return points, t, np.tile(mean, (8, 3, 1))


def lighter(v, f, target):
    same, back = np.unique(np.round(v[:, P], 5), axis=0, return_inverse=True)
    g = back.ravel()[f]
    _, first = np.unique(np.sort(g, 1), axis=0, return_index=True)
    first = first[(np.diff(np.sort(g[first], 1), axis=1) > 0).all(1)]
    f, g = f[first], g[first]
    n = len(same)
    piece = sp.csgraph.connected_components(sp.coo_matrix((np.ones(2 * len(g)), (np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]])), (n, n)), False)[1][g[:, 0]]
    area = np.linalg.norm(np.cross(same[g[:, 1]] - same[g[:, 0]], same[g[:, 2]] - same[g[:, 0]]), axis=1)
    parts = []
    for i in np.unique(piece):
        q = piece == i
        size = np.linalg.norm(np.ptp(same[g[q]].reshape(-1, 3), 0))
        if size > SMALLEST: parts.append((np.where(q)[0], area[q].sum() ** .6, size < LINKS))
    # share the triangles by size; what a small piece cannot use goes to the others
    count, share, link = (np.array(x) for x in zip(*((len(q), a, small) for q, a, small in parts)))
    wanted = np.minimum(count, 6.)
    count, share = count[~link], share[~link]
    scale = target / share.sum()
    for _ in range(30): scale *= target / np.clip(share * scale, LEAST, count).sum() if target < count.sum() else 1
    wanted[~link] = np.clip(share * scale, LEAST, count)
    middle = np.array([0, 1.25, 0])
    done = [small and ring(same, g[q], v[f[q]][:, :, UV], middle) or thin(same, g[q], v[f[q]][:, :, UV], int(round(w))) for (q, _, small), w in zip(parts, wanted)]
    start = np.cumsum([0] + [len(x[0]) for x in done])
    p, t, uv = np.concatenate([x[0] for x in done]), np.concatenate([x[1] + s for x, s in zip(done, start)]), np.concatenate([x[2] for x in done])
    facing = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    size = np.linalg.norm(facing, axis=1)
    t, uv, facing = t[size > 1e-12], uv[size > 1e-12], (facing / size.clip(1e-12)[:, None])[size > 1e-12]
    # normals and joints come from the closest original point on the same side of the sheet and the same patch of texture
    corner, way, at = t.ravel(), np.repeat(facing, 3, 0), uv.reshape(-1, 2)
    d, near = cKDTree(v[:, P]).query(p[corner], k=16)
    cost = d / .01 + 2 * (1 - (v[near][:, :, N] * way[:, None]).sum(-1)) + np.linalg.norm(v[near][:, :, UV] - at[:, None], axis=-1) * 20
    own = near[np.arange(len(near)), cost.argmin(1)]
    out = v[own].copy()
    out[:, P], out[:, UV] = p[corner], at
    _, first, back = np.unique(np.c_[corner, own, np.round(at * 4096)], axis=0, return_index=True, return_inverse=True)
    return out[first], back.ravel().reshape(-1, 3)


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for kind in KINDS:
        total = 0
        for part, target in TRIANGLES.items():
            if not os.path.isfile(os.path.join(DATA, f'{kind}_{part}.smesh')): continue
            v, f = lighter(*read(f'{kind}_{part}'), target)
            write(f'{kind}_{part}_mid', v, f)
            if len(f) > 1.5 * target: print('  ', part, len(f), 'triangles, many small links')
            total += len(f) if part in ('tunic', 'kit', 'armour0', 'board0') or part == 'coat' and not os.path.isfile(os.path.join(DATA, f'{kind}_tunic.smesh')) else 0
        print(kind, 'one soldier without his head:', total, 'triangles', flush=True)
