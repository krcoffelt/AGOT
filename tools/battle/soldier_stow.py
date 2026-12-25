"""Free a soldier's hands, for a ladder. python soldier_stow.py (needs scipy)

Splits every *_kit.smesh: *_hands.smesh keeps the gauntlets and bracers, *_stow.smesh holds his weapon slung on his back or
sheathed at his hip, and *_rack.smesh the back and rim of the shield on his back. The painted boards become *_slung<n>.smesh.
A man who fights without a shield wears *_hands and *_held.smesh: the weapon alone, with a longer grip and blade on the sword so
that there is room for two hands. The same goes for the _mid copies. Run it again after the kit, the boards or the scabbard in
soldier_armour.py change. The format is described in bake_unreal.py.
"""
import struct
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

DATA = Path(__file__).resolve().parents[2]/'unreal/Strand/Content/StrandData'
ARM, HAND, WEAPON, BLADE, SHIELD = range(5)
unit = lambda v: v/np.linalg.norm(v)


def read(name):
    b = (DATA/f'{name}.smesh').read_bytes()
    n, m = struct.unpack_from('<II', b, 4)
    return np.frombuffer(b, '<f4', n*17, 12).reshape(n, 17).copy(), np.frombuffer(b, '<u4', m, 12+n*68).reshape(-1, 3)


def write(name, v, t):
    used = np.unique(t)
    new = np.zeros(len(v), '<u4')
    new[used] = np.arange(len(used))
    (DATA/f'{name}.smesh').write_bytes(b'SMSH'+struct.pack('<II', len(used), t.size)+v[used].astype('<f4').tobytes()+new[t].tobytes())
    print(f'{name}: {len(t):,} triangles')


def joint(v): return v[np.arange(len(v)), 8+v[:, 12:16].argmax(1)].astype(int)


def label(v, t):
    """What each loose piece of a full kit is. Bracers and gauntlets come in mirrored pairs; the rest is equipment."""
    _, w = np.unique(v[:, :3].round(4), axis=0, return_inverse=True)
    e = w.ravel()[t]
    n = e.max()+1
    piece = connected_components(coo_matrix((np.ones(2*len(e)), (e[:, :2].T.ravel(), e[:, 1:].T.ravel())), (n, n)), False)[1][w.ravel()]
    j, out = joint(v), np.zeros(len(v), int)
    boxes = {}
    for q in np.unique(piece):
        on = np.flatnonzero(piece == q)
        p = v[on, :3]
        boxes[q] = on, j[on[0]], np.r_[p.min(0), p.max(0)]
    def paired(q):
        on, side, box = boxes[q]
        other = np.array([-box[3], box[1], box[2], -box[0], box[4], box[5]])
        twin = {6: 12, 12: 6, 7: 13, 13: 7}[side]
        return any(s == twin and len(o) == len(on) and np.abs(b-other).max() < .045 for o, s, b in boxes.values())
    for q, (on, side, box) in boxes.items():
        if side > 13: continue      # the string of a bow is left behind
        if side in (6, 12): out[on] = ARM if paired(q) else SHIELD
        elif paired(q): out[on] = HAND
        else: out[on] = BLADE if side == 13 and box[2] > .05 and box[5] > .3 and box[5] < 1.2 else WEAPON
    out[j > 13] = BLADE
    return out


def place(v, source, target, start, end, bone):
    """Carry vertices from one frame to another: rows of source and target are matching directions, start goes to end."""
    turn = target.T@source
    assert np.linalg.det(turn) > .99
    v = v.copy()
    v[:, :3] = (v[:, :3]-start)@turn.T+end
    v[:, 3:6] = v[:, 3:6]@turn.T
    v[:, 8:16] = [bone, 0, 0, 0, 1, 0, 0, 0]
    return v


HILT, ALONG = np.array([-.535, .93, .105]), unit(np.array([0., .22, 1.]))


def longsword(v):
    """The same sword with room for a second hand: 115 mm more grip behind the first one, and a blade a sixth longer."""
    v = v.copy()
    s = (v[:, :3]-HILT)@ALONG
    more = np.where(s < -.10, -.115*np.clip((-.10-s)/.06, 0., 1.), 0.)+.165*np.maximum(s-.05, 0.)
    v[:, :3] += more[:, None]*ALONG
    return v


def frame(a, b):
    a = unit(np.asarray(a, float))
    b = unit(b-a*np.dot(a, b))
    return np.array([a, b, np.cross(a, b)])


if __name__ == '__main__':
    for army in ('wardens', 'levy'):
        for kind in ('swordsman', 'spearman', 'archer'):
            name = f'{army}_{kind}'
            full, faces = read(name+'_kit')
            parts = label(full, faces)
            tree = cKDTree(full[:, :3])
            shield = None
            if (parts == SHIELD).any():
                p = full[parts == SHIELD, :3]
                middle = p.mean(0)
                axes = np.linalg.svd(p-middle, full_matrices=False)[2]
                out = axes[2]
                # The boss stands out in front, the arm lies behind.
                if np.dot(middle-full[parts == ARM][full[parts == ARM][:, 0] > 0, :3].mean(0), out) < 0: out = -out
                # A kite narrows towards the ground.
                long = np.array([0., 0., 1.])
                wide = np.cross(out, long)
                z = (p-middle)@long
                span = lambda on: np.ptp((p-middle)[on]@wide)
                low = -long if span(z < np.quantile(z, .12)) < span(z > np.quantile(z, .88)) else long
                depth = ((p-middle)@out).min()
                shield = frame(low, out), frame([.10, -1., 0.], np.array([0., -.12, -1.])), middle, np.array([0., 1.23, -.165+depth])
            for lod in ('', '_mid'):
                v, t = read(name+'_kit'+lod)
                what = parts if not lod else parts[tree.query(v[:, :3])[1]]
                bone = joint(v)
                gear = v.copy()
                on = what == SHIELD
                if shield: gear[on] = place(v[on], *shield, 2)
                on = what == WEAPON
                if kind == 'swordsman':
                    hilt = np.array([-.535, .93, .105])
                    side = (.191 if army == 'wardens' else .209)+.025
                    gear[on] = place(v[on], frame([0., .22, .85], np.array([1., 0., 0.])), frame([.09, -1., -.58], np.array([1., 0., 0.])), hilt, np.array([side, 1.045, 0.]), 0)
                elif kind == 'spearman':
                    gear[on] = place(v[on], frame([0., 0., 1.], np.array([0., 1., 0.])), frame([.07, 1., -.06], np.array([0., 0., 1.])), np.array([-.54, .94, .5]), np.array([-.30, 1.60, -.235]), 2)
                else:
                    gear[on] = place(v[on], frame([0., 0., 1.], np.array([0., 1., 0.])), frame([.62, .78, 0.], np.array([0., 0., 1.])), v[on, :3].mean(0)*[1, 1, 0]+[0, 0, .04], np.array([.03, 1.25, -.27]), 2)
                corner = what[t]
                write(name+'_hands'+lod, v, t[np.isin(corner, (ARM, HAND)).all(1)])
                write(name+'_stow'+lod, gear, t[(corner == WEAPON).all(1)])
                if shield:
                    write(name+'_rack'+lod, gear, t[(corner == SHIELD).all(1)])
                    write(name+'_held'+lod, longsword(v) if kind == 'swordsman' else v, t[np.isin(corner, (WEAPON, BLADE)).all(1)])
                    for n in range(4):
                        v, t = read(f'{name}_board{n}{lod}')
                        write(f'{name}_slung{n}{lod}', place(v, *shield, 2), t)
