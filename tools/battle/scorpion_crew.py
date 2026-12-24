"""Make the four men who work a scorpion, from the army's own archers.

    python3 tools/battle/scorpion_crew.py            (needs numpy and scipy)

Writes scorpion_crew_levy and scorpion_crew_wardens (three levels each, the archer without his bow) and scorpion_crew.sanim, a bank of
clips on the soldiers' 17 joints. The machine's measurements are those of scorpion.py and StrandScorpion.h:

  Idle      stands and looks up            Walk   Fall     goes down in the fire and stays there
  WindL/R   the man at the left or right hand wheel, hand over hand, one turn of both hands to the clip
  Aim       the captain at the tiller. This one runs over the bow's pitch from its lowest to its highest, not over time
  Carry     holds a bolt upright beside him
  Load      from Carry to laying the bolt in its groove; FScorpions::Carried moves the bolt the same way
"""
import struct, sys
from math import pi
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from bake_unreal import Glb, ROOT, mesh_file
from soldier_combat import Skeleton, turn, ramp, foot_cycle, collapse, X, Y, Z, rotate

DATA = ROOT / 'Content/StrandData'
PIVOT, WINDING, LOWEST, HIGHEST = 2.1, 0.42, -0.12, 0.74      # as in StrandScorpion.h
WHEEL_X, AXLE_U, AXLE_F, TURN = 0.56, -0.10, -2.02, 2.03     # the wheels, and how fast they turn while it is wound, radians a second


def world(u, f, pitch): return PIVOT + f * np.sin(pitch) + u * np.cos(pitch), f * np.cos(pitch) - u * np.sin(pitch)


def body(a, n, hips, lean, twist=0., cant=0., nod=0., look=0.):
    lean, twist, cant, nod, look = (np.broadcast_to(np.asarray(v, float), n) for v in (lean, twist, cant, nod, look)); a.put('hips', hips, turn(.3 * lean, .35 * twist, .3 * cant)); a.put('spine', a.point('hips', 'spine'), turn(.65 * lean, .65 * twist, .6 * cant)); a.put('chest', a.point('spine', 'chest'), turn(lean, twist, cant))
    a.put('neck', a.point('chest', 'neck'), turn(.5 * lean + .4 * nod, .5 * twist + .5 * look, .4 * cant)); a.put('head', a.point('neck', 'head'), turn(nod, look, 0 * nod))


def feet(a, n, left, right, heel=(0., 0.), out=.22):
    for sign, s, at, h in ((1, 'L', left, heel[0]), (-1, 'R', right, heel[1])):
        h = np.broadcast_to(h, n); ankle = np.broadcast_to(np.asarray(at, float), (n, 3)).copy(); ankle[:, 1] += .095 + .10 * np.sin(np.maximum(h, 0)); a.limb('legA' + s, 'legB' + s, 'foot' + s, a.point('hips', 'legA' + s), ankle, [.25 * sign, 0., 1.], turn(h, out * sign, 0.))


def hand(a, n, s, palm, pitch, yaw, roll, pole):
    """Bring the palm to a place. The fist's own forward and downward axes give the wrist."""
    q = turn(*(np.broadcast_to(np.asarray(v, float), n) for v in (pitch, yaw, roll))); palm = np.broadcast_to(np.asarray(palm, float), (n, 3)); wrist = palm - rotate(q, np.array([0., -.085, .015])); a.limb('armA' + s, 'armB' + s, 'hand' + s, a.point('chest', 'armA' + s), wrist, np.asarray(pole, float), q)


def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def grips(k):
    """The bolt in the loader's own space while he lays it in: nock and direction. FScorpions::Carried has the same sum."""
    k = np.atleast_1d(np.asarray(k, float)); e = smooth(k)[:, None]; u, f = world(.215, DRAWN + .03, WINDING)
    first, last = np.array([-.34, .02, .24]), np.array([f - LOAD_F, u, LOAD_X]); up, along = np.array([.04, .9984, .04]), np.array([np.cos(WINDING), np.sin(WINDING), 0.])
    d = up * (1 - e) + along * e; d /= np.linalg.norm(d, axis=1, keepdims=True); return first * (1 - e) + last * e + Z * .16 * np.sin(pi * e) + Y * .10 * np.sin(pi * e), d


DRAWN, LOAD_X, LOAD_F = -.78, .44, -.62      # the claw at full draw, and where the loader stands: beside the beam, facing it


def clips(names, rest):
    out = {}
    def start(n): return Skeleton(names, rest, n)
    # ---- Idle
    n = 121; t = np.linspace(0, 1, n); s = np.sin(2 * pi * t); a = start(n); hips = np.stack([.018 * s, .925 + .004 * np.cos(4 * pi * t), 0 * t], 1); body(a, n, hips, .03 + .012 * s, .10 * np.sin(2 * pi * t + 1), .02 * s, -.16 + .05 * np.sin(4 * pi * t), .38 * s); feet(a, n, [.13, 0, .06], [-.13, 0, -.04])
    hand(a, n, 'L', np.stack([.30 + .01 * s, .82 + .004 * s, .06 + .02 * s], 1), -.12, .15, .10, [.5, -.2, -1]); hand(a, n, 'R', np.stack([-.30 + .01 * s, .82 - .004 * s, .08 - .02 * s], 1), -.12, -.15, -.10, [-.5, -.2, -1]); out['Idle'] = 4., a.pose
    # ---- Walk
    n = 43; t = np.linspace(0, 1, n); a = start(n); c = np.cos(2 * pi * (t - .045)); hips = np.stack([.028 * np.sin(2 * pi * (t - .035)), .905 - .022 * np.cos(4 * pi * t), 0 * t], 1); body(a, n, hips, .08, .14 * c, -.03 * np.sin(2 * pi * t), -.02)
    for sign, side in ((1, 'L'), (-1, 'R')):
        delta, pitch = foot_cycle((t + (.5 if sign < 0 else 0.)) % 1., Z, True, False, 1.35); ankle = np.tile([.10 * sign, .095, -.018], (n, 1)) + delta; a.limb('legA' + side, 'legB' + side, 'foot' + side, a.point('hips', 'legA' + side), ankle, [.12 * sign, 0., 1.], turn(pitch, .08 * sign, 0.))
        w = -sign * np.cos(2 * pi * (t - .06)); hand(a, n, side, np.stack([sign * (.31 - .03 * np.abs(w)), .86 + .06 * w * w, .06 + .24 * w], 1), -.1 - .5 * w, .1 * sign, .08 * sign, [sign * .5, -.2, -1])
    out['Walk'] = 1.05, a.pose
    # ---- at the wheels: each hand takes a spoke high up behind the axle and drags it down past the hip
    u, f = world(AXLE_U, AXLE_F, WINDING); r, top, low = .56, .92, -.38; cycle = 2 * (top - low) / TURN
    for sign, name in ((1, 'WindL'), (-1, 'WindR')):
        n = 65; t = np.linspace(0, 1, n); a = start(n); near = WIND_F; wheel = -sign * (WIND_X - WHEEL_X)
        def path(p):
            pull = p < .5; k = np.where(pull, p * 2, (p - .5) * 2); ang = np.where(pull, top + (low - top) * k, low + (top - low) * smooth(k)); away = np.where(pull, 0, np.sin(pi * k)); return np.stack([wheel + 0 * p, u + r * np.sin(ang), f - r * np.cos(ang) - near - .13 * away], 1), ang, away
        pl, al, wl = path(t % 1.); pr, ar, wr = path((t + .5) % 1.); work = np.cos(4 * pi * (t - .02)); swing = np.cos(2 * pi * t)
        hips = np.stack([.02 * swing + wheel * .25, .83 - .045 * np.cos(4 * pi * (t - .2)), -.07 + .02 * work], 1); body(a, n, hips, .36 - .10 * np.cos(4 * pi * (t - .2)), .20 * np.cos(2 * pi * t) , .05 * swing, .02, 0.); feet(a, n, [.17, 0, .23], [-.17, 0, -.27], (0., .22))
        for side, at, ang, k in (('L', pl, al, 1), ('R', pr, ar, -1)): at = at + X * .035 * k; hand(a, n, side, at, -1.15 - .5 * ang, .1 * k, .25 * k, [.8 * k, -.8, -.2])
        out[name] = cycle, a.pose
    # ---- at the tiller, over the whole tilt
    n = 65; p = np.linspace(LOWEST, HIGHEST, n); a = start(n); h, g = world(-.13, -2.62, p); g = np.full(n, AIM_AHEAD); drop = smooth((1.05 - h) / .85); hips = np.stack([0 * p, .925 - .40 * drop + .03 * smooth((h - 1.7) / .4), -.05 - .16 * drop], 1); body(a, n, hips, .10 + .72 * drop - .10 * smooth((h - 1.6) / .5), .0, .0, -.10 - .50 * smooth((p - .1) / .6) + .10 * drop, .0); feet(a, n, [.16, 0, .20], [-.17, 0, -.28], (0., .15 + .75 * drop))
    for k, side in ((1, 'L'), (-1, 'R')): hand(a, n, side, np.stack([.37 * k + 0 * p, h, g], 1), -1.25 + .25 * drop, .1 * k, .9 * k, [.75 * k, -.75, -.25])
    out['Aim'] = 1., a.pose
    # ---- with a bolt
    def bolt(k, sway=0.):
        n = len(k); a = start(n); nock, d = grips(k); e = smooth(k); hips = np.stack([.02 * sway + 0 * e, .925 + .045 * e - .03 * np.sin(pi * e), .10 * e], 1); body(a, n, hips, .04 - .10 * e + .10 * np.sin(pi * e), -.18 * (1 - e), .0, -.10 - .45 * e, .15 * (1 - e)); feet(a, n, [.14, 0, .07], [-.15, 0, -.05 + 0], (.55 * e, .55 * e))
        low, high = 1.02 * (1 - e) + .10 * e, 1.36 * (1 - e) + .52 * e; at = lambda dist: nock + d * dist[:, None]
        hand(a, n, 'R', at(low), -1.2 - .9 * e, -.2, -.5, [-.8, -.7, -.3]); hand(a, n, 'L', at(high), -1.3 - .9 * e, .2, .5, [.8, -.7, .1]); return a.pose
    t = np.linspace(0, 1, 91); out['Carry'] = 3., bolt(0 * t, np.sin(2 * pi * t)); out['Load'] = 1., bolt(np.linspace(0, 1, 61))
    out['Fall'] = collapse('B', names, rest, out['Idle'][1])
    return out


WIND_X, WIND_F = .80, -2.52                  # where the men at the wheels stand
AIM_AHEAD = .42                              # the captain keeps this far behind the tiller


def strip(v, t):
    """Take the bow, its string and any arrow out of the archer's hands: loose pieces that a hand carries and that are longer than a hand."""
    key, at = np.unique(np.round(v[:, :3], 4), axis=0, return_inverse=True); at = at.reshape(-1); group = np.arange(len(key)); w = at[t]
    while True:
        low = group[w].min(1); new = group.copy(); np.minimum.at(new, w.ravel(), np.repeat(low, 3)); new = new[new]
        if (new == group).all(): break
        group = new
    g = group[at]; lead = v[np.arange(len(v)), 8 + v[:, 12:16].argmax(1)]; drop = set()
    for k in np.unique(g):
        i = g == k; held = np.isin(lead[i], (7, 13)).mean(); size = np.ptp(v[i][:, :3], axis=0)
        if held > .9 and size.max() > .24: drop.add(k)
    keep = ~np.isin(g[t[:, 0]], list(drop)); return t[keep], int((~keep).sum())


def main():
    g = Glb(ROOT / 'Art/levy_archer.glb'); skin = g.j['skins'][0]; names = [g.j['nodes'][j]['name'] for j in skin['joints']]; inverse = g.get(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1); rest = np.linalg.inv(inverse.astype(float))[:, :3, 3]
    made = clips(names, rest); head, rows, first = [], [], 0
    for name, (seconds, pose) in made.items(): assert np.isfinite(pose).all(), name; head.append(struct.pack('<16sIIf', name.encode(), first, first + len(pose) - 1, seconds)); rows.append(pose.astype('<f4')); first += len(pose)
    (DATA / 'scorpion_crew.sanim').write_bytes(b'SANM' + struct.pack('<III', len(names), len(head), first) + b''.join(head) + np.concatenate(rows).tobytes()); print(f'{len(head)} clips, {first} rows')
    for army in ('levy', 'wardens'):
        for lod in range(3):
            b = (DATA / f'{army}_archer_lod{lod}.smesh').read_bytes(); n, m = struct.unpack('<II', b[4:12]); v = np.frombuffer(b, '<f4', n * 17, 12).reshape(n, 17); t = np.frombuffer(b, '<u4', m, 12 + n * 68).reshape(-1, 3).astype(int); t, gone = strip(v, t); used, back = np.unique(t, return_inverse=True); mesh_file(DATA / f'scorpion_crew_{army}_lod{lod}.smesh', (v[used], back.reshape(-1))); print(army, lod, len(t), 'triangles,', gone, 'taken away')


if __name__ == '__main__': main()
