"""Heads for the people the player can be. They match the painted portraits in Content/Interface, and unlike the
soldiers' heads they wear no helmet, so they have a full head of hair.

  python hero.py jeyne          one or more names, separated by commas

Writes Content/StrandData/hero_N_head.smesh and Art/Textures/T_FaceHeroN_{BaseColor,Normal,ORM}.jpg, where N is the
number in Core/StrandHeroes.cpp. The texture layout is that of build.py, with one difference: the fifth lock is a solid
rope of hair for braids, and its last rows are the cord that ties them.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import build as BD
from build import *

CHEST = 2
ROPE = (1280 + 4 * 96, 1280 + 5 * 96)      # pixels across; hair above row 984, cord below

SCALP.update(flax=(.345, .250, .140), straw=(.270, .185, .095), copper=(.250, .082, .026), sable=(.034, .022, .0155))
HAIR_COLOR.update(flax=HAIR_COLOR['fair'], straw=HAIR_COLOR['fair'], copper=HAIR_COLOR['red'], sable=HAIR_COLOR['dark'])

HEROES = dict(
    jeyne=dict(index=0, person=P(.14, .62, .38, 'oval fine fulllip', 'mane', 'sable', 'none', 'hazel', male=0, freckles=.35),
               look=dict(rough_skin=.35, dirt=1.1, scar_depth=.55, line=dict(up=-.007, peak=.002)), bones={'cheek/cheek-bones-incr': .5, 'chin/chin-width-incr': .25},
               cut=[(.040, 1.646), (.045, 1.636), (.049, 1.627), (.054, 1.616)],
               mane=dict(gather=(.026, 1.572, -.096), body=.029, wave=.0105, curl=10.5, stray=170), weather=(.94, .85, .79), braid=dict(side=1, end=1.285, radius=.0205), loose=(300, .17, .34)),
    pate=dict(index=1, person=P(.58, .80, .62, 'square broad heavybrow deepset', 'long', 'dark', 'full', 'brown', 'nose'),
              look=dict(dirt=2.0), grizzle=.30, weather=(.86, .72, .64)),
    ellyn=dict(index=2, person=P(.08, .55, .36, 'oval fine snub', 'mane', 'copper', 'none', 'green', male=0, freckles=2.2),
               look=dict(rough_skin=.35, dirt=1.0, line=dict(up=-.006, peak=0.)), bones={'cheek/cheek-bones-incr': .6, 'chin/chin-width-decr': .2}, weather=(.95, .86, .80),
               mane=dict(gather=(-.020, 1.580, -.080), body=.024, wave=.0105, curl=10.5, stray=120), fall=dict(side=-1, end=1.255, count=230), loose=(420, .20, .30)),
    gaemon=dict(index=3, person=P(.05, .68, .36, 'oval fine jut highbrow', 'free', 'flax', 'none', 'bluegreen'),
                look=dict(rough_skin=.6, dirt=.8), weather=(.93, .82, .74), free=dict(length=.215, wave=.0115, curl=10., back=.42, part=.026)),
    alys=dict(index=4, person=P(.22, .60, .36, 'oval fine highbrow heavybrow', 'mane', 'black', 'none', 'dark', male=0),
              look=dict(rough_skin=.35, dirt=1.0, line=dict(up=-.004, peak=.003)), bones={'cheek/cheek-bones-incr': .7, 'chin/chin-width-incr': .3, 'chin/chin-height-incr': .2}, weather=(.88, .76, .68),
              mane=dict(gather=(.004, 1.588, -.100), body=.021, wave=.0085, curl=9., stray=170), loose=(380, .20, .30),
              fall=dict(side=1, end=1.36, count=150, path=[(.002, 1.600, -.098), (.006, 1.575, -.122), (.012, 1.540, -.142), (.018, 1.490, -.168), (.024, 1.430, -.188), (.028, 1.36, -.196)])),
    wat=dict(index=5, person=P(.66, .85, .72, 'square broad bull heavybrow deepset', 'shaved', 'grey', 'full', 'brown'),
             look=dict(dirt=1.7, hair_color=(.42, .27, .20)), cut=[(.026, 1.752), (.031, 1.740), (.034, 1.728), (.040, 1.716)], weather=(.90, .74, .66)),
    meg=dict(index=6, person=P(.10, .58, .36, 'oval fine fulllip', 'mane', 'straw', 'none', 'green', male=0, freckles=.8),
             look=dict(rough_skin=.35, dirt=1.0, line=dict(up=-.006, peak=0.)), bones={'cheek/cheek-bones-incr': .5, 'nose/nose-point-up': .2}, weather=(.94, .82, .74),
             cut=[(.038, 1.650), (.044, 1.641), (.050, 1.632), (.056, 1.622)],
             mane=dict(gather=(.026, 1.575, -.096), body=.026, wave=.0095, curl=9.5, stray=170), braid=dict(side=1, end=1.270, radius=.0250), loose=(360, .18, .32)),
    aethan=dict(index=7, person=P(.24, .85, .55, 'square broad heavybrow deepset', 'free', 'sable', 'goatee', 'brown'),
                look=dict(dirt=1.5), weather=(.80, .64, .53), free=dict(length=.165, wave=.0150, curl=19., back=.50, part=-.030), stubble=(.0050, 15000), trim=dict(moust=.55, beard=.72)),
)
for _name, _h in HEROES.items(): FOLK[_name] = _h['person']


def look(name, usual=BD.look):
    """What folk.look makes of the person, with the hero's own exceptions."""
    L = usual(name)
    L.update(HEROES[name].get('look', {}))
    for k, w in HEROES[name].get('bones', {}).items(): L['recipe']['face'][k] = L['recipe']['face'].get(k, 0) + w
    return L


BD.look = look


# ------------------------------------------------------------------ hair
def mane(s, gather, body, wave, curl, stray=0, n=26000):
    """Hair combed back off the brow and over the ears to one point at the nape, in loose waves."""
    rng = s.rng
    h = s.hairline()
    dens = sstep(-.004, .016, h) ** 1.4 * (.6 + .4 * sstep(-.3, .3, noise(s.v, 40, 2)))
    p, nn, _ = scatter(s.v, s.f, dens, n, rng)

    def over(d):
        m = nrm(d * A(1.05, .4, 0) + A(0, .12, -.70))
        low = sstep(.25, -.15, d[:, 1])[:, None]
        return m * (1 - low) + nrm(d * A(.85, .5, .2) + A(0, .02, -.75)) * low
    q = s.sc.comb(p, np.array(gather), k=20, body=body, via=over, seed=3, spread=.017)
    t = np.linspace(0, 1, 20)[None]
    lock = noise(p + 21, 30, 2)[:, None]
    free = np.sin(np.pi * np.clip(t * 1.05, 0, 1)) ** .7
    out = nrm(q - s.sc.C)
    across = nrm(np.cross(np.gradient(q, axis=1), out))
    q = q + across * (wave * np.sin(t * curl + lock * 16) * free)[..., None] + out * (.5 * wave * (1 + np.sin(t * curl * 1.15 + lock * 23)) * free)[..., None]
    HR.curves('mane', None, B(q))
    if stray:
        # single locks the wind has lifted off the rest, each its own way
        i = rng.choice(len(q), stray, False)
        up = (rng.uniform(.004, .017, (stray, 1)) * free + .010 * np.sin(t * rng.uniform(6, 15, (stray, 1)) + rng.uniform(0, 6, (stray, 1))) * free)
        side = rng.normal(0, .013, (stray, 1)) * np.sin(t * rng.uniform(3, 8, (stray, 1))) * free
        HR.curves('stray', None, B(q[i] + out[i] * up[..., None] + across[i] * side[..., None]))


def free(s, length, wave, curl, back, part, n=26000, steps=26):
    """A man's hair, long and untied: it lies over the skull away from the parting, clears the brow and the ears, and hangs."""
    rng = s.rng
    dens = sstep(-.004, .014, s.hairline()) ** 1.3 * (.6 + .4 * sstep(-.3, .3, noise(s.v, 40, 2)))
    p, nn, _ = scatter(s.v, s.f, dens, n, rng)
    lock = noise(p + 31, 34, 2)[:, None]
    tint = noise(p + 77, 60, 2)
    top = sstep(1.70, 1.79, p[:, 1])
    side = np.where(p[:, 0] > part, 1., -1.)
    L = length * (.80 + .30 * top) * (1 + .16 * lock[:, 0] + rng.uniform(-.12, .10, n))
    lift = .003 + rng.uniform(0, 1, n) ** .8 * (.012 + .012 * top)
    d = nrm(np.c_[side * (.25 + .75 * top), .15 * top, -back - .7 * sstep(.02, .07, p[:, 2])] + .35 * nn)
    q = p.copy()
    out = [p - nn * .0006]
    step = L / (steps - 1)
    for i in range(1, steps):
        hang = sstep(1.745, 1.655, q[:, 1])[:, None]
        aim = nrm(np.c_[side * .55, np.full(n, -.55), np.full(n, -back)]) * (1 - hang) + np.array([0, -1., -.10]) * hang
        turn = .24 + .30 * hang
        d = nrm(d * (1 - turn) + aim * turn)
        q = q + d * step[:, None]
        # outside the skull above, outside ears, cheeks and neck below
        u = q - s.sc.C
        r = np.linalg.norm(u, axis=1)
        need = s.sc.rad(u / r[:, None]) + lift * min(1, i / 5)
        far = need + .010 + .03 * sstep(1.72, 1.64, q[:, 1])
        k = np.where(q[:, 1] > 1.655, np.clip(1, need / r, np.maximum(far, need) / r), 1)
        q = s.sc.C + u * k[:, None]
        flat = np.hypot(q[:, 0], q[:, 2] + .012)
        least = np.interp(q[:, 1], [1.53, 1.57, 1.61, 1.66, 1.70], [.080, .078, .084, .088, .070]) + .7 * lift
        k = np.where(q[:, 1] < 1.70, np.maximum(1, least / np.maximum(flat, 1e-3)), 1)
        q = np.c_[q[:, 0] * k, q[:, 1], (q[:, 2] + .012) * k - .012]
        # close to the head: hair this long has weight
        flat = np.hypot(q[:, 0], q[:, 2] + .012)
        most = np.interp(q[:, 1], [1.53, 1.60, 1.66, 1.72], [.098, .100, .102, .108]) + .8 * lift
        k = 1 - .5 * sstep(1.74, 1.69, q[:, 1]) * (1 - np.minimum(1, most / flat))
        q = np.c_[q[:, 0] * k, q[:, 1], (q[:, 2] + .012) * k - .012]
        # never across the face
        q[:, 2] = np.where((q[:, 1] < 1.715) & (q[:, 2] > .030), .030 + (q[:, 2] - .030) * .55, q[:, 2])
        out.append(q.copy())
    q = np.stack(out, 1)
    t = np.linspace(0, 1, steps)[None]
    out = nrm(q - s.sc.C)
    across = nrm(np.cross(np.gradient(q, axis=1), out))
    # neighbours gather into locks, and each lock waves in its own time
    c = rng.choice(n, n // 70, False)
    own = c[cKDTree(p[c]).query(p)[1]]
    q = q + (q[own] - q[:, :1] * 0 - q) * (.72 * sstep(.15, .8, t))[..., None]
    phase = (rng.uniform(0, 6.28, n)[own])[:, None]
    pace = curl * rng.uniform(.8, 1.25, n)[own][:, None]
    q = q + across * (wave * np.sin(t * pace + phase) * sstep(.06, .5, t))[..., None] + out * (.8 * wave * (1 + np.cos(t * pace + phase)) * sstep(.06, .5, t))[..., None]
    HR.curves('mane', None, B(q))
    i = rng.choice(n, 240, False)
    w = sstep(.2, 1, t)
    HR.curves('stray', None, B(q[i] + out[i] * (rng.uniform(.004, .022, (240, 1)) * w)[..., None] + across[i] * (rng.normal(0, .012, (240, 1)) * w)[..., None]))


def tresses(s, count, length, spread):
    """Long locks that have come loose at the temples and the brow."""
    rng = s.rng
    h = s.hairline()
    p, nn, _ = scatter(s.v, s.f, bell(h - .006, .007) * (s.v[:, 1] > 1.655) * (s.v[:, 2] > -.02) * sstep(.026, .042, np.abs(s.v[:, 0])), count, rng)
    sg = np.sign(p[:, 0])
    d = nrm(np.c_[sg * spread, .05 - .7 * sstep(.03, .06, np.abs(p[:, 0])), -.10 + .2 * rng.normal(size=len(p))] + nn * .55)
    q = grow(p - nn * .0006, nn, d, length * rng.uniform(.45, 1.1, len(p)), 16, rng, grav=1.9, wob=.8, clump=.6, clumpn=16)
    t = np.linspace(0, 1, 16)[None]
    turn = noise(p + 9, 60, 2)[:, None] * 9
    q[..., 0] += .010 * np.sin(t * 9 + turn) * t
    q[..., 2] += .008 * np.cos(t * 8 + turn) * t
    # beside the face, not across it: outside the cheeks, and in front of the ears
    r = np.abs(q[..., 0])
    clear = np.interp(q[..., 1], [1.50, 1.56, 1.62, 1.66, 1.70], [.060, .064, .073, .076, .066]) * sstep(.02, .09, q[..., 2] + .06)
    q[..., 0] = np.sign(p[:, :1]) * np.maximum(r, np.where(t > .2, clear, 0))
    HR.curves('loose', None, B(q))



def braid_line(side, end, index, clear, path=None):
    """From the nape round the neck, over the collarbone and down the breast, on top of whatever the person wears there:
    build the armour first."""
    P_ = [(.026 * side, 1.590, -.098), (.046 * side, 1.562, -.106), (.082 * side, 1.538, -.080), (.100 * side, 1.526, -.030), (.112 * side, 1.516, .034),
          (.104 * side, 1.492, .098), (.098 * side, 1.450, .142), (.092 * side, 1.400, .176), (.090 * side, 1.345, .194), (.088 * side, end, .200)]
    C = catmull(np.array(path or P_), 9)
    out = nrm(C - np.c_[0 * C[:, 0], C[:, 1], np.full(len(C), -.02)] + A(0, .02, 0))
    out[:, 1] += 2.2 * sstep(1.485, 1.52, C[:, 1])
    out = nrm(out)
    worn = []
    for part in ('dress', 'armour'):
        try: v, f = smesh.read(f'hero_{index}_{part}')
        except FileNotFoundError: continue
        on = v[:, 8] == CHEST
        worn += [v[on, :3], v[f[on[f].all(1)]][:, :, :3].mean(1)]
    if worn:
        worn = np.concatenate(worn)
        for _ in range(3):
            push = np.zeros(len(C))
            for i, (c, o) in enumerate(zip(C, out)):
                d = worn - c
                along = d @ o
                near = (np.linalg.norm(d - along[:, None] * o, axis=1) < clear * .9) & (along > -.09) & (along < .11)
                if near.any() and i > 8: push[i] = max(0, along[near].max() + clear * .62)
            C = C + out * gaussian_filter1d(np.maximum(push, gaussian_filter1d(push, 2)), 2.5)[:, None]
    return C, out


def rope(c, out, R, u0, along0, sides=10, tile=.13):
    """One lock of a braid: a tube with the solid hair strip running along it, folded back and forth."""
    T, N, S = HR.frame_along(c, out)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    ring = lambda r: c[:, None] + S[:, None] * (np.cos(a)[None, :, None] * r[:, None, None]) + N[:, None] * (np.sin(a)[None, :, None] * r[:, None, None] * .80)
    p = ring(R)
    n = nrm(S[:, None] * np.cos(a)[None, :, None] * .8 + N[:, None] * np.sin(a)[None, :, None])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] / tile + along0
    fold = np.abs((L % 2) - 1)
    # hairs run slantwise round the lock
    x = np.abs(((a / np.pi + u0)[None] + .35 * L[:, None]) % 2 - 1)
    px = np.stack([ROPE[0] + 5 + x * (ROPE[1] - ROPE[0] - 10), np.repeat((330 + fold * 640)[:, None], sides + 1, 1)], -1)
    i = (np.arange(len(c) - 1)[:, None] * (sides + 1) + np.arange(sides)).ravel()
    f = np.concatenate([np.c_[i, i + 1, i + sides + 2], np.c_[i, i + sides + 2, i + sides + 1]])
    return p.reshape(-1, 3), n.reshape(-1, 3), f, px.reshape(-1, 2)


def fall(spec, index, rng):
    """Loose curls drawn forward over one shoulder and lying on the breast. The inner ones come first."""
    side, n = spec['side'], spec['count']
    P_ = [(.020 * side, 1.592, -.080), (.062 * side, 1.575, -.052), (.080 * side, 1.555, .000), (.078 * side, 1.528, .052), (.074 * side, 1.485, .108), (.070 * side, 1.420, .152), (.066 * side, 1.350, .176), (.062 * side, spec['end'], .184)]
    C, _ = braid_line(side, spec['end'], index, .012, spec.get('path', P_))
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    at = np.linspace(0, 1, 34)
    C = np.stack([np.interp(at * L[-1], L, C[:, j]) for j in range(3)], 1)
    out = nrm(C * (1, 0, 1) + A(0, .25, 0))
    T, N, S = HR.frame_along(C, out)
    a, r = rng.uniform(0, 2 * np.pi, n), np.sqrt(rng.uniform(0, 1, n))
    r = np.sort(r)
    wide = np.interp(at, [0, .18, .55, .85, 1], [.018, .027, .046, .044, .030])[None]
    x, y = np.cos(a)[:, None] * r[:, None] * wide, (.30 + .62 * np.sin(a)[:, None] * r[:, None]) * wide
    # each curl winds at its own pace
    pace, ph = rng.uniform(17, 30, (n, 1)), rng.uniform(0, 6.28, (n, 1))
    curl = .0165 * sstep(.05, .45, at)[None] * rng.uniform(.5, 1.25, (n, 1))
    x, y = x + curl * np.sin(at * pace + ph), y + curl * .8 * np.cos(at * pace + ph)
    q = C[None] + S[None] * x[..., None] + N[None] * y[..., None]
    # they end at different heights
    stop = rng.uniform(.62, 1., n)
    return np.stack([np.stack([np.interp(at * e, at, k[:, j]) for j in range(3)], 1) for k, e in zip(q, stop)])


def body_weights(p):
    """Hair lying on the body: the skull above, the neck between, the breast below."""
    w = np.zeros((len(p), 64))
    low = sstep(1.555, 1.515, p[:, 1])
    head = sstep(1.555, 1.595, p[:, 1])
    w[:, CHEST], w[:, HEAD] = low, head
    w[:, NECK] = np.maximum(0, 1 - low - head)
    return w


def braid_mesh(spec, index, rng, seg=84):
    """Three woven locks, a cord near the end, the loose tail and the hairs that have worked out of it."""
    C, out = braid_line(spec['side'], spec['end'], index, spec['radius'])
    # even steps along the line
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    at = np.linspace(0, L[-1], seg)
    C = np.stack([np.interp(at, L, C[:, j]) for j in range(3)], 1)
    out = nrm(np.stack([np.interp(at, L, out[:, j]) for j in range(3)], 1))
    t = at / at[-1]
    R = spec['radius'] * np.interp(t, [0, .06, .30, .85, 1], [.85, 1., 1.03, .84, .70])
    T, N, S = HR.frame_along(C, out)
    phase = np.r_[0, np.cumsum(2 * np.pi * np.diff(at) / (4.4 * R[1:]))]
    parts, fuzz = [], []
    for j in range(3):
        f = phase + j * 2 * np.pi / 3
        c = C + S * (.58 * R * np.sin(f))[:, None] + N * (.40 * R * np.sin(2 * f))[:, None]
        p, n, tri, px = rope(c, N, R * .60, j * .7, j * .4)
        parts.append(pack(p, n, tri, px, body_weights(p), np.repeat(.80 + .2 * np.cos(2 * f + 1.2), 11)))
        # flyaway hairs
        i = rng.integers(2, seg - 8, 40)
        th = rng.uniform(0, np.pi, 40)
        d = S[i] * np.cos(th)[:, None] + N[i] * np.sin(th)[:, None]
        k = np.linspace(0, 1, 7)[None, :, None]
        run = np.stack([c[np.minimum(i + 2 * m, seg - 1)] for m in range(7)], 1)
        fuzz.append(run + d[:, None] * (R[i][:, None, None] * (.55 + .5 * np.sin(np.pi * k))))
    # the cord
    e = seg - 4
    a = np.linspace(0, 2 * np.pi, 13)
    for m in range(4):
        c = C[e] + T[e] * (m - 1.5) * .0042
        rows = [c + T[e] * z + (S[e] * np.cos(a)[:, None] + N[e] * np.sin(a)[:, None] * .85) * r for z, r in ((-.0021, .0150), (-.001, .0166), (.001, .0166), (.0021, .0150))]
        p = np.concatenate(rows)
        n = np.tile(S[e] * np.cos(a)[:, None] + N[e] * np.sin(a)[:, None], (4, 1))
        i = (np.arange(3)[:, None] * 13 + np.arange(12)).ravel()
        tri = np.concatenate([np.c_[i, i + 1, i + 14], np.c_[i, i + 14, i + 13]])
        px = np.c_[ROPE[0] + 8 + np.tile(a / (2 * np.pi), 4) * 80, np.repeat([992, 1000, 1008, 1016], 13)]
        parts.append(pack(p, n, tri, px, body_weights(p)))
    # the tail below it
    a, r = rng.uniform(0, 2 * np.pi, 260), np.sqrt(rng.uniform(0, 1, 260))
    k = np.linspace(0, 1, 8)[None, :, None]
    side = (S[e] * np.cos(a)[:, None] + N[e] * np.sin(a)[:, None] * .7) * (r * .013)[:, None]
    tail = C[e] + T[e] * (k * .085 * rng.uniform(.55, 1., (260, 1, 1))) + side[:, None] * (.75 + .7 * np.sin(np.minimum(k * 1.9, 2.3)) * (1 - .5 * k))
    return parts, np.concatenate(fuzz), tail


# ------------------------------------------------------------------ one head
def capture_hero(name):
    h = HEROES[name]
    s, strands = capture(name)
    keep = {}

    def hold(layer, roots, pts, *a, **k): keep.setdefault(layer, []).append(G(np.asarray(pts, float)))
    HR.curves = hold
    cropped(s, [(1., None)], .020, 40000, stand=.05, clump=.5)
    strands['comb'] = np.concatenate([v for k, x in keep.items() if k.startswith('comb') for v in x])
    if 'stubble' in h:
        # short hairs over the whole jaw, under a longer beard on the chin
        keep.clear()
        beard(s, [(1., None)], *h['stubble'], 1.)
        q = np.concatenate([v for x in keep.values() for v in x])
        k = strands['comb'].shape[1]
        strands['comb'] = np.concatenate([strands['comb'], q[:, np.linspace(0, q.shape[1] - 1, k).round().astype(int)]])
    for k, much in h.get('trim', {}).items():
        if k in strands: strands[k] = strands[k][:, :1] + (strands[k] - strands[k][:, :1]) * much
    if 'mane' in h: mane(s, **h['mane'])
    if 'free' in h: free(s, **h['free'])
    if 'loose' in h: tresses(s, *h['loose'])
    for k in ('mane', 'loose', 'stray'):
        if k in keep: strands[k] = np.concatenate(keep[k])
    if FOLK[name]['hair'] == 'shaved': strands.pop('comb')
    return s, strands


def head(name):
    h = HEROES[name]
    index = list(FOLK).index(name)
    s, strands = capture_hero(name)
    s.style = FOLK[name]
    tag = f"Hero{h['index']}"
    if not os.environ.get('MESH_ONLY'):
        textures(s, strands, bake(s), name, index, tag)
        if 'weather' in h: weather(tag, h['weather'])
        if 'grizzle' in h: grizzle(tag, h['grizzle'], index)
        ropes(tag, name, index)
        if FOLK[name]['color'] in ('black', 'sable'): matte(tag)
        if 'cut' in h: wound(s, tag, h['cut'])
    v, f = meshes(s, strands, False, 1.8)
    rng = np.random.default_rng(40 + index)
    bv, bn, bf, raw = low(s)
    tree = cKDTree(bv)
    centre = A(0, 1.675, -.012)
    parts = [(v, f)]

    def lay_cards(q, count, width, seg, kinds, normal, weigh, dark=.72):
        p, px, along, root, t = cards(q, count, width, normal, kinds, seg, rng)
        parts.append(pack(p, normal(p), t, px, weigh(p, along, root), dark + (1 - dark) * sat(along / max(along.max(), 1e-3) * 2.2)))
    around = lambda c: nrm(nrm(c - centre) * A(1, .9, 1) + .0)
    on_head = lambda p, along, root: np.eye(64)[np.full(len(p), HEAD)]
    if 'mane' in strands:
        q = strands['mane']
        far = np.linalg.norm(q[:, 8] - s.sc.C, axis=1)
        order = np.argsort(far)
        shells = np.array_split(order, 3)
        for part, count, width, dark in zip(shells, (330, 330, 360), (.017, .014, .0105), (.45, .62, .80)):
            lay_cards(q[part], count, width, 13 if 'free' in h else 9, [0, 1, 2, 3], around, on_head, dark)
    if 'stray' in strands: lay_cards(strands['stray'], 170, .0060, 10, [3, 5, 6], around, on_head, .75)
    if 'loose' in strands:
        lay_cards(strands['loose'], 72, .0095, 9, [0, 2, 3, 5], around, lambda p, a, r: hair_weights(p, a, np.eye(64)[np.full(len(p), HEAD)], 'hair'))
    if 'fall' in h:
        q = fall(h['fall'], h['index'], rng)
        out = lambda c: nrm(c - A(0, 0, -.03) - np.c_[0 * c[:, 0], c[:, 1], 0 * c[:, 0]])
        for part, dark in zip(np.array_split(q, 2), (.5, .85)): lay_cards(part, len(part), .0125, 16, [0, 1, 2, 3], out, lambda p, a, r: body_weights(p), dark)
    if 'braid' in h:
        solid, fuzz, tail = braid_mesh(h['braid'], h['index'], rng)
        parts += solid
        out = lambda c: nrm(c - A(0, 0, -.03) - np.c_[0 * c[:, 0], c[:, 1], 0 * c[:, 0]])
        on_body = lambda p, along, root: body_weights(p)
        lay_cards(fuzz, 110, .0042, 5, [5, 6], out, on_body, .9)
        lay_cards(tail, 70, .0085, 5, [0, 1, 3], out, on_body, .8)
    v, f = smesh.merge(*parts)
    smesh.write(f"hero_{h['index']}_head", v, f)
    print(name, h['index'], len(v), 'points', len(f), 'triangles', flush=True)


def weather(tag, tone):
    """Skin that has been out in the sun and the wind."""
    path = os.path.join(ART, f'T_Face{tag}_BaseColor.jpg')
    im = (np.asarray(Image.open(path), np.float32) / 255) ** 2.2
    im[:, :SKIN_W] *= np.array(tone, np.float32)
    Image.fromarray((np.clip(im, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)).save(path, quality=92, subsampling=0)


def matte(tag):
    """Dusty dark hair: a wide flat lock near the skin must not shine like a cap."""
    path = os.path.join(ART, f'T_Face{tag}_ORM.jpg')
    im = np.asarray(Image.open(path)).copy()
    cell = im[320:, 1280:1952, 1]
    cell[:] = np.clip(cell * .45 + 118, 0, 235).astype(np.uint8)
    Image.fromarray(im).save(path, quality=91, subsampling=0)


def grizzle(tag, share, index):
    """Grey hairs among the dark ones, on the hair cards."""
    from scipy.ndimage import gaussian_filter
    path = os.path.join(ART, f'T_Face{tag}_BaseColor.jpg')
    im = (np.asarray(Image.open(path), np.float32) / 255) ** 2.2
    g = gaussian_filter(np.random.default_rng(index).normal(size=(704, 672)), (40, .8))
    grey = sstep(0, .5, g / g.std() - np.quantile(g / g.std(), 1 - share))[..., None]
    cell = im[320:, 1280:1952]
    cell[:] = mix(cell, np.array((.20, .185, .165)) * (.5 + cell.mean(-1, keepdims=True) / max(cell.mean(), 1e-4) * .5), .8 * grey)
    Image.fromarray((np.clip(im, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)).save(path, quality=91, subsampling=0)


def wound(s, tag, line):
    """A cut a few hours old: a dark split, raw edges, bruised skin round it and a little dried blood that ran down."""
    v, n, f, raw = low(s)
    who, bary = raster(place(raw)[f])
    on = who >= 0
    p = (v[f[who[on]]] * bary[on][..., None]).sum(1)
    c = catmull(np.array([(x, y, 0.) for x, y in line]), 16)[:, :2]
    d, i = cKDTree(c).query(p[:, :2])
    t = i / (len(c) - 1)
    d = np.where(p[:, 2] > .03, d, 1.) + .0009 * noise(p * 1. + 4, 320, 2)
    width = .0011 * np.sin(np.pi * np.clip(t * .92 + .04, 0, 1)) ** .7 + 1e-5
    drips = np.zeros(len(p))
    for k, (at, length) in enumerate(((.25, .010), (.52, .022), (.80, .013))):
        x, y = c[int(at * (len(c) - 1))]
        fall = (y - p[:, 1]) / length
        drips = np.maximum(drips, sstep(.0011, .0004, np.abs(p[:, 0] - x - .0010 * np.sin(fall * 5 + k))) * (fall > 0) * sstep(1.05, .6, fall) * (p[:, 2] > .03))
    path = os.path.join(ART, f'T_Face{tag}_BaseColor.jpg')
    im = (np.asarray(Image.open(path), np.float32) / 255) ** 2.2
    skin = im[on]
    skin = mix(skin, skin * (.92, .42, .40), .75 * np.exp(-(d / .0055) ** 2)[:, None])
    skin = mix(skin, np.array((.115, .012, .010)), (.72 * drips)[:, None])
    skin = mix(skin, np.array((.23, .028, .022)), sstep(2.6, 1.2, d / width)[:, None])
    skin = mix(skin, np.array((.045, .005, .005)), sstep(1.1, .4, d / width)[:, None])
    im[on] = skin
    Image.fromarray((np.clip(im, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)).save(path, quality=91, subsampling=0)


def ropes(tag, name, index):
    """Paints the solid strip and the cord into the finished maps."""
    rng = np.random.default_rng(index)
    w, hgt = ROPE[1] - ROPE[0], 704
    x, y = np.meshgrid(np.arange(w), np.arange(hgt))
    lanes = np.zeros((hgt, w), np.float32)
    for size, amount in ((2., .55), (4.5, .35), (11., .35)):
        n = int(w / size) + 3
        g = rng.normal(0, 1, (6, n))
        row = y / hgt * 5
        i, j = np.minimum(row.astype(int), 4), np.minimum((x / size).astype(int), n - 2)
        fr, fc = row - i, x / size - j
        lanes += amount * ((g[i, j] * (1 - fr) + g[i + 1, j] * fr) * (1 - fc) + (g[i, j + 1] * (1 - fr) + g[i + 1, j + 1] * fr) * fc)
    hue = np.array(SCALP[FOLK[name]['color']])
    colour = hue * np.clip(1.0 + .42 * lanes, .2, 2.0)[..., None] * (1.32, 1.28, 1.23)
    cord = y > 664
    twist = .75 + .35 * np.sin((x + 2.2 * y) * .55)
    colour = np.where(cord[..., None], np.array((.16, .018, .016)) * twist[..., None], colour)
    path = lambda kind: os.path.join(ART, f'T_Face{tag}_{kind}.jpg')
    for kind in ('BaseColor', 'ORM'):
        im = np.asarray(Image.open(path(kind))).copy()
        cell = im[320:1024, ROPE[0]:ROPE[1]]
        if kind == 'BaseColor': cell[:] = (srgb(colour) * 255 + .5).astype(np.uint8)
        else: cell[:] = np.stack([np.clip(225 + 30 * lanes, 120, 255), np.where(cord, 190, 118), np.full(lanes.shape, 255)], -1).astype(np.uint8)
        Image.fromarray(im).save(path(kind), quality=91, subsampling=0)


if __name__ == '__main__':
    for who in sys.argv[1].split(','): head(who)
