"""Paint the coats. python coat.py SKIN.npz OUTDIR [COAT ...]

Nothing here is photographed. The relief comes from the sculpture itself, finer than the mesh can carry, and the hairs
are drawn along the way a horse's coat lies: down the face, back along the neck and body, down the legs. Colour comes
from where a point lies on the horse, so legs, muzzle, ears and topline darken as they do on real animals.
"""
import sys, cv2, numpy as np
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from scipy import ndimage as nd
from scipy.spatial import cKDTree
import sculpt
from rig import *

SIZE = 4096
EYE_UV, EYE_WIDE = (.4545, .2250), .027


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c < .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055) * 255
def blur(a, s): return cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)


def bake(uv, tri, values, size):
    """Spread per-vertex values over the left half of the page; returns the picture and what is covered."""
    out = np.zeros((size, size // 2, values.shape[1]), np.float32); hit = np.zeros((size, size // 2), bool); p = np.stack([uv[:, 0], 1 - uv[:, 1]], -1) * size - .5; lim = np.array([size // 2, size])
    for t in tri:
        a, b, c = p[t]; lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0); hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, lim); area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9 or (hi <= lo).any(): continue
        x, y = np.arange(lo[0], hi[0])[None], np.arange(lo[1], hi[1])[:, None]; u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area; v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area; k = (u >= -.02) & (v >= -.02) & (u + v <= 1.02); j, i = np.nonzero(k)
        out[j + lo[1], i + lo[0]] = np.stack([1 - u - v, u, v], -1)[k] @ values[t]; hit[j + lo[1], i + lo[0]] = True
    return out, hit


def spread(a, hit): at = nd.distance_transform_edt(~hit, return_distances=False, return_indices=True); return a[at[0], at[1]]


def relief(p):      # the sculpture's own normal, with veins and folds, at each point
    for _ in range(2):
        e = .0024; g = np.stack([(sculpt.field(*(p + d).T, True) - sculpt.field(*(p - d).T, True)) / (2 * e) for d in np.eye(3) * e], 1); f = sculpt.field(*p.T, True); p = p - np.clip(f, -.004, .004)[:, None] * g / np.maximum((g ** 2).sum(1, keepdims=True), .3)
    return np.c_[unit(g), f]


def noise(P, scale, seed):      # smooth noise in the horse's own space, so it crosses the seams
    G = np.random.default_rng(seed).random((40, 40, 40)).astype(np.float32); q = np.moveaxis(P / scale, -1, 0) % 40; return nd.map_coordinates(G, q, order=1, mode='grid-wrap')


def dapples(P, size, seed):
    r = np.random.default_rng(seed); c = r.random((26000, 3)) * [.55, 1.4, 2.6] - [.05, -.75, 1.2]; d, _ = cKDTree(c).query(P.reshape(-1, 3), 2, workers=-1); return smooth(.03, .75, (d[:, 1] - d[:, 0]) / size).reshape(P.shape[:-1])


def lay(P):
    """The way the hair lies, as a direction in space."""
    y, z = P[..., 1], P[..., 2]; back = np.zeros(P.shape, np.float32); back[..., 2] = -1; back[..., 1] = -.30 - .9 * smooth(1.35, 1.0, y); back[..., 0] = .10
    leg = smooth(1.02, .86, y); down = np.array([0, -1., -.12]); neck = smooth(.42, .62, z) * smooth(1.25, 1.42, y); nd_ = np.array([.10, -.95, -.45]); s = (P - sculpt.POLL) @ sculpt.S; face = smooth(-.02, .06, s) * (y > 1.35) * smooth(.80, .92, z); fd = np.array([.18, *(sculpt.S[1:])]); chest = smooth(.60, .74, z) * smooth(1.36, 1.24, y); cd = np.array([.35, -1, .0])
    f = back
    for w, d in ((neck, nd_), (chest, cd), (leg, down), (face, fd)): f = f * (1 - w[..., None]) + d * w[..., None]
    ear = (P - sculpt.EAR0) @ sculpt.EARD; e = smooth(.02, .05, ear) * (y > 2.02); return unit(f * (1 - e[..., None]) + sculpt.EARD * e[..., None])


def strands(flow, steps, seed, grain=1.):
    """Smear noise along the lie of the hair: thousands of fine overlapping hairs."""
    h, w = flow.shape[:2]; r = np.random.default_rng(seed); a = r.random((h, w)).astype(np.float32); a = blur(a, grain) if grain > .3 else a; a = (a - a.mean()) / a.std(); X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); total = a.copy(); fx, fy = flow[..., 0], flow[..., 1]
    for sign in (1, -1):
        x, y = X.copy(), Y.copy()
        for i in range(steps): x += sign * cv2.remap(fx, x, y, cv2.INTER_LINEAR); y += sign * cv2.remap(fy, x, y, cv2.INTER_LINEAR); total += cv2.remap(a, x, y, cv2.INTER_LINEAR) * (1 - i / steps)
    return total / total.std()


COATS = dict(      # linear colours: body, topline, belly and flank, points; then the options
    Bay=((.105, .039, .017), (.050, .018, .008), (.165, .077, .037), (.0095, .0078, .0070), dict(socks=dict(hl=.24), dirt=.35)),
    DarkBay=((.044, .018, .0105), (.018, .0085, .0060), (.095, .042, .021), (.0080, .0068, .0062), dict(dapple=.25, dirt=.45)),
    Black=((.0125, .0105, .0102), (.0090, .0080, .0080), (.0200, .0155, .0135), (.0085, .0075, .0073), dict(dapple=.22, dirt=.40)),
    Grey=((.330, .325, .315), (.250, .247, .243), (.46, .455, .44), (.075, .073, .073), dict(legs=.80, dapple=.60, hoof=(.085, .075, .062), dirt=.45, roan=.35)),
    White=((.52, .50, .465), (.47, .45, .415), (.56, .53, .49), (.40, .375, .335), dict(legs=.40, hoof=(.10, .085, .066), nose=(.075, .055, .050), snip=(.42, .20, .17), spots=(.60, .62, (.055, .045, .042)), dirt=.60)),
    Chestnut=((.125, .044, .0185), (.075, .025, .011), (.18, .083, .040), (.105, .037, .016), dict(legs=.5, blaze=1., socks=dict(hl=.34, hr=.27, fl=.22), hoof=(.12, .095, .068), nose=(.060, .036, .030), dirt=.40)),
    RoughBay=((.115, .052, .029), (.034, .019, .017), (.22, .122, .068), (.020, .0145, .0125), dict(legs=.75, patches=(.75, (.021, .0155, .0175)), roan=.30, dirt=.75, hoof=(.13, .10, .068))),
    IronGrey=((.066, .064, .066), (.030, .028, .029), (.150, .148, .146), (.018, .0165, .0165), dict(legs=.70, dapple=.70, pale=(.22, .215, .21), roan=.60, dirt=.60, tan=.25)),
    FleaGrey=((.43, .42, .40), (.40, .39, .37), (.50, .485, .455), (.020, .017, .0165), dict(legs=.95, spots=(.95, .55, (.050, .040, .040)), rust=.45, roan=.40, dirt=.50, hoof=(.13, .095, .062))),
    DraftGrey=((.37, .365, .35), (.25, .255, .262), (.45, .435, .40), (.27, .225, .155), dict(legs=.55, patches=(.60, (.060, .064, .072)), smudge=.80, roan=.45, dapple=.25, dirt=.65, tan=.45, hoof=(.05, .042, .036))),
    Dun=((.250, .150, .073), (.150, .080, .036), (.36, .245, .140), (.014, .0110, .0095), dict(stripe=(.018, .012, .010), dirt=.45, nose=(.018, .014, .013))),
    Palomino=((.225, .126, .054), (.160, .080, .032), (.36, .24, .130), (.235, .140, .066), dict(legs=.3, blaze=.8, socks=dict(hr=.30, hl=.20), hoof=(.13, .10, .070), nose=(.050, .035, .031), dapple=.30, dirt=.45)))


def cells(P, count, seed, size):
    """Scattered spots of uneven size; 1 inside one."""
    r = np.random.default_rng(seed); c = r.random((count, 3)) * [.36, 2.1, 2.6] - [.03, 0, 1.3]; d, i = cKDTree(c).query(P.reshape(-1, 3), 1, workers=-1); R = size * r.uniform(.35, 1.5, count) ** 2; return smooth(1.15, .6, d / R[i]).reshape(P.shape[:-1])


def main(skin, out, names):
    d = np.load(skin); uv, tri, v, n = d['body0_uv'], d['body0_t'], d['body0_v'], d['body0_n']; nv, nt = d['skin0']; uv, v, n, tri = uv[:nv], v[:nv], n[:nv], tri[:nt]; tri = tri[(uv[tri][:, :, 0] <= .5001).all(1)]
    e1, e2 = v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]; u1, u2 = uv[tri[:, 1]] - uv[tri[:, 0]], uv[tri[:, 2]] - uv[tri[:, 0]]; det = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]; ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)[:, None]
    Tu, Tv = (e1 * u2[:, 1:] - e2 * u1[:, 1:]) * inv, (e2 * u1[:, :1] - e1 * u2[:, :1]) * inv; TU, TV = np.zeros_like(v), np.zeros_like(v); w = np.abs(det)[:, None]      # how the skin moves across the page, in metres
    for k in range(3): np.add.at(TU, tri[:, k], Tu * w); np.add.at(TV, tri[:, k], Tv * w)
    area = np.zeros((len(v), 1)); [np.add.at(area, tri[:, k], w) for k in range(3)]; TU /= np.maximum(area, 1e-12); TV /= np.maximum(area, 1e-12); half = SIZE // 2
    A, hit = bake(uv, tri, np.c_[v, n, TU, TV, d['body0_ao'][:, None]].astype(np.float32), half); q = A[hit]; parts = np.array_split(q[:, :3].astype(float), 12)
    import os; keep = skin + '.relief.npy'
    if os.path.exists(keep) and os.path.getmtime(keep) > max(os.path.getmtime(skin), os.path.getmtime(sculpt.__file__)): R = np.load(keep)
    else:
     with ProcessPoolExecutor(4, mp_context=get_context('spawn')) as pool: R = np.concatenate(list(pool.map(relief, parts))); np.save(keep, R)
    base = unit(q[:, 3:6]); good = (np.abs(R[:, 3]) < .003) & ((R[:, :3] * base).sum(1) > .35) & (q[:, 1] > .10) & ~((np.abs(q[:, 1] - .97) < .06) & (np.abs(q[:, 2] - .32) < .05)); m = np.where(good[:, None], R[:, :3], base); tu = q[:, 6:9]; tu = unit(tu - base * (tu * base).sum(1, keepdims=True)); tv = np.cross(base, tu); tv *= np.sign((tv * q[:, 9:12]).sum(1, keepdims=True)); T = np.stack([(m * tu).sum(1), (m * tv).sum(1), (m * base).sum(1)], -1)
    full = lambda a: cv2.resize(a, (half, SIZE), interpolation=cv2.INTER_LINEAR); keep = np.zeros((*hit.shape, 3), np.float32); keep[hit] = T; N3 = full(cv2.GaussianBlur(spread(keep, hit), (0, 0), .9)); S = spread(A, hit); P = full(S[..., :3]); AO = full(S[..., 12]); on = full(hit.astype(np.float32)) > .5
    lie = lay(S[..., :3]); U, V = S[..., 6:9], S[..., 9:12]; fu, fv = (lie * U).sum(-1) / np.maximum((U * U).sum(-1), 1e-9), (lie * V).sum(-1) / np.maximum((V * V).sum(-1), 1e-9); flow = np.stack([fu, -fv], -1).astype(np.float32); flow = full(flow / np.maximum(np.linalg.norm(flow, axis=-1, keepdims=True), 1e-9)); flow = np.dstack([blur(flow[..., 0], 3), blur(flow[..., 1], 3)]); flow /= np.maximum(np.linalg.norm(flow, axis=-1, keepdims=True), .05)
    hair = strands(flow, 11, 1, .55); lock = strands(flow, 22, 2, 2.2); hair = np.clip(hair, -2.5, 2.5); lock = np.clip(lock, -2.5, 2.5)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; up = full(S[..., 4]); side = full(S[..., 3]); s, t = (P - sculpt.POLL) @ sculpt.S, (P - sculpt.POLL) @ sculpt.T; n1, n2, n3 = noise(P, .16, 1), noise(P, .045, 2), noise(P, .012, 3); wob = (n1 - .5) * .10 + (n2 - .5) * .05 + lock * .006; front = z > 0
    heel, toe = np.where(front, sculpt.shrink(.443), sculpt.shrink(-.855)), np.where(front, .597, sculpt.shrink(-.701)); rise = .062 + .030 * np.clip((z - heel) / (toe - heel), 0, 1.2); hoof = smooth(.004, -.002, y - rise - (n2 - .5) * .003); sole = (y < .004)
    low = smooth(.80, .52, y + wob * 1.3 + np.where(front, .06, -.03)); head = smooth(.0, .10, s) * (y > 1.35) * smooth(.80, .92, z); nose = smooth(.47, .56, s + (n2 - .5) * .03 + lock * .004) * head; ears_h = (P - sculpt.EAR0) @ sculpt.EARD; ears = smooth(.03, .12, ears_h) * (y > 2.02); inner = ears_h > .004; inner = inner & (y > 2.02) & (AO < .72)
    eye = np.linalg.norm(P - sculpt.EYE, axis=-1); lids = smooth(.0355, .0300, eye); ring = smooth(.075, .036, eye); nd2 = np.linalg.norm((P - np.array(sculpt.H(.052, .580, .053))) * [.6, 1, 1], axis=-1); hole = smooth(.024, .012, nd2) * (AO < .75); lips = np.exp(-((t - .112) / .007) ** 2) * smooth(.52, .54, s) * head
    top = smooth(.30, .98, up) * (1 - head) * (y > 1.3); under = smooth(-.1, -.85, up) * (y > .7) * (1 - head); flank = smooth(-.12, -.28, z) * smooth(-.52, -.34, z) * smooth(1.30, 1.0, y) * (y > .85); barrel = smooth(.80, 1.10, y) * (1 - head) * (1 - under * .7); dap = dapples(P, .052, 5); face = smooth(.030, .016, np.abs(x) + (n2 - .5) * .022 + lock * .0016) * smooth(.045, .09, s) * smooth(.60, .54, s) * smooth(.12, .06, t)
    cavity = np.clip(.50 + .62 * AO, .35, 1.) * np.clip(1 + .10 * lock * .5 + .11 * hair * .55, .6, 1.5); nail = np.clip(1 + .22 * np.sin(noise(P * [1, 9, 1], .10, 8) * 40) * .4 + .18 * (n3 - .5) + .10 * hair, .5, 1.5)
    def mix(a, b, w): w = np.asarray(w, np.float32)[..., None]; return a * (1 - w) + np.asarray(b, np.float32) * w
    ex, ey = np.meshgrid((np.arange(half) + .5) / SIZE, 1 - (np.arange(SIZE) + .5) / SIZE); er = np.hypot(ex - EYE_UV[0], ey - EYE_UV[1]) / EYE_WIDE; ea = np.arctan2(ey - EYE_UV[1], ex - EYE_UV[0]); eyes = er < 1.12
    def eyeball():
        fibre = noise(np.stack([np.cos(ea) * 3, np.sin(ea) * 3, er * .25], -1), .10, 6); r = er * 100; c = np.empty((SIZE, half, 3), np.float32); c[:] = (.026, .0115, .0050); c *= (.55 + .9 * fibre)[..., None]; c = mix(c, (.012, .006, .004), smooth(44, 54, r)); c = mix(c, (.05, .034, .028), smooth(66, 90, r)); pupil = np.hypot((ex - EYE_UV[0]) / 1.75, ey - EYE_UV[1]) / EYE_WIDE * 100; return mix(c, (.0025, .0028, .0036), smooth(17.5, 15, pupil))
    ball = eyeball(); tx, ty = N3[..., 0], N3[..., 1]; bump = cv2.Sobel(blur(tx, 2.2), cv2.CV_32F, 1, 0, ksize=5) - cv2.Sobel(blur(ty, 2.2), cv2.CV_32F, 0, 1, ksize=5); bump = np.clip(bump / (3.2 * bump[on].std()), -1, 1)      # above 0 on veins and ridges, below in creases
    mud_h = np.where(front, .40, .48) + (n1 - .5) * .42 + (n2 - .5) * .16; mud = smooth(mud_h, mud_h * .25, y) * np.clip(.35 + 1.1 * noise(P, .022, 12) + .20 * lock * .5, 0, 1); splash = smooth(.72, .92, noise(P, .020, 13)) * smooth(1.05, .55, y) * smooth(.45, .7, n1); fine = cells(P, 52000, 21, .0044); coarse = cells(P, 2600, 22, .0150); patch = smooth(.46, .68, noise(P, .19, 31) * .42 + noise(P, .070, 32) * .30 + noise(P, .024, 33) * .20 + noise(P, .009, 34) * .08 + lock * .016)
    def paint(name):
        body, dark, light, points, o = COATS[name]; legs = o.get('legs', 1.); hoofc = o.get('hoof', (.040, .033, .028)); nosec = o.get('nose', (.0135, .0115, .0110)); c = np.empty((SIZE, half, 3), np.float32); c[:] = body
        c = mix(c, dark, .60 * top + .25 * np.clip(n1 - .3, 0, 1) * barrel); c = mix(c, light, np.clip(.55 * under + .40 * flank + .25 * smooth(.40, .47, s) * head * (1 - nose), 0, 1)); c = mix(c, body, .3 * noise(P, .35, 4) * barrel)
        if 'dapple' in o: c = mix(c, light, o['dapple'] * dap * barrel * (.35 + .65 * n1))
        if 'patches' in o: c = mix(c, o['patches'][1], o['patches'][0] * patch * np.clip(barrel + .5 * low + .35 * (1 - head), 0, 1) * (1 - .75 * under))
        if 'pale' in o: c = mix(c, o['pale'], .85 * head * smooth(.10, .30, s))
        if 'tan' in o: c = mix(c, (.20, .125, .060), o['tan'] * np.clip(.7 * flank + .6 * under + .5 * smooth(.62, .4, y) , 0, 1) * (.4 + n1 * .8))
        if 'rust' in o: c = mix(c, (.27, .145, .062), o['rust'] * smooth(.52, .75, noise(P, .13, 41)) * np.clip(smooth(-.40, -.62, z) + smooth(.45, .7, z) * (1 - head), 0, 1) * smooth(1.45, 1.1, y))
        c = mix(c, points, legs * low * (1 - o.get('smudge', 0)) + legs * low * o.get('smudge', 0) * smooth(.35, .7, n1)); c = mix(c, points, legs * ears * .75); c = mix(c, points, legs * ring * .45)
        if 'smudge' in o: c = mix(c, (.045, .046, .050), o['smudge'] * np.exp(-((y - np.where(front, .56, .66)) / .12) ** 2) * smooth(.30, .62, n1 * .6 + n2 * .4))      # dark knees and hocks
        if 'stripe' in o: c = mix(c, o['stripe'], .85 * smooth(.030, .012, np.abs(x) + lock * .003) * (up > .5) * (z < .45) * (y > 1.2)); c = mix(c, o['stripe'], .45 * (np.sin(y * 95 + n1 * 5) > .3) * smooth(.75, .6, y) * smooth(.42, .55, y))
        if 'spots' in o: amount, few, dark_ = o['spots']; c = mix(c, dark_, amount * fine * smooth(few, few - .35, 1 - n1 * .9) * (y > .5)); c = mix(c, dark_, .75 * amount * coarse * smooth(.55, .75, n1 + .25 * smooth(-.3, -.7, z)) * (1 - head) * (y > .8))
        if 'roan' in o: c = c * (1 + o['roan'] * (.30 * np.clip(hair, -1.6, 2.2) + .09 * np.clip(lock, -1.5, 2)))[..., None]
        c = c * (1 + .26 * (noise(P, .085, 14) - .5) + .30 * (noise(P, .30, 15) - .5))[..., None] * (1 + .24 * np.maximum(bump, 0) + .42 * np.minimum(bump, 0))[..., None]
        c *= cavity[..., None]; bare = np.array(nosec) * np.ones(3)
        if 'snip' in o: bare = mix(np.broadcast_to(bare, c.shape), o['snip'], smooth(.030, .010, np.abs(x + .006) + (n2 - .5) * .03) * smooth(.12, .02, t) * .9)
        c = mix(c, bare * (1 + .5 * (n3 - .5) + .12 * hair)[..., None], nose * .88); c = mix(c, bare * .8, np.clip(lids + lips * .8, 0, 1)); c = mix(c, bare * .35, hole); c = mix(c, np.array(body) * .35 + .004, inner * .75)
        sides = []
        for k in 'lr':
            q = c
            if o.get('blaze'): q = mix(q, np.array([.50, .47, .43]) * cavity[..., None], face * o['blaze'] * (1 - nose * .25))
            for leg, h in o.get('socks', {}).items():
                if leg[1] == k: q = mix(q, np.array([.45, .42, .38]) * cavity[..., None], (front == (leg[0] == 'f')) * smooth(h + .012, h - .012, y + wob * .35) * (y < .5))
            if o.get('dirt'): q = mix(q, np.array([.115, .080, .048]) * np.clip(.75 + .5 * (n2 - .5) + .12 * hair, .4, 1.3)[..., None], np.clip(o['dirt'] * (.95 * mud + .5 * splash), 0, .85))
            q = mix(q, np.array(hoofc) * nail[..., None] * (1 - .35 * smooth(.03, .0, y))[..., None], hoof); q = mix(q, (.105, .075, .046), hoof * (.25 + .55 * smooth(.35, .7, n2)) * o.get('dirt', 0)); q = mix(q, (.022, .018, .015), hoof * sole); q = np.where(eyes[..., None], ball, q); sides.append(q)
        img = np.concatenate([sides[0], sides[1][:, ::-1]], 1); cv2.imwrite(f'{out}/T_Horse{name}_BaseColor.jpg', srgb(img).round().astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 93])
    def rest():
        furry = (1 - hoof) * (1 - .75 * nose) * (1 - lids) * (1 - .8 * hole); h = (hair * .055 + lock * .085) * furry + nose * (n3 - .5) * .9 + hoof * .5 * (nail - 1); gx, gy = cv2.Sobel(h.astype(np.float32), cv2.CV_32F, 1, 0) / 8, cv2.Sobel(h.astype(np.float32), cv2.CV_32F, 0, 1) / 8
        m = np.stack([N3[..., 0] / np.maximum(N3[..., 2], .25) - gx * 1.6, -(N3[..., 1] / np.maximum(N3[..., 2], .25)) - gy * 1.6, np.ones_like(gx)], -1); m[eyes] = [0, 0, 1]; m = unit(m); m = np.concatenate([m, m[:, ::-1] * [-1, 1, 1]], 1); cv2.imwrite(f'{out}/T_Horse_Normal.jpg', ((m + 1) * 127.5).round().astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])      # green points down, as Unreal wants
        rough = .60 + .06 * low + .05 * head + .08 * under - .05 * top + .10 * (n1 - .5) - .035 * lock * .5 + .02 * hair; rough = np.where(nose > .5, .58, rough); rough = rough * (1 - lids) + .24 * lids; rough = rough * (1 - hole) + .35 * hole; rough = rough * (1 - hoof) + .55 * hoof; rough = np.where(eyes, .045, rough); ao = np.where(eyes, 1, np.clip(.12 + .95 * AO, 0, 1)); o = np.stack([np.zeros_like(ao), np.clip(rough, .04, .95), ao], -1); o = np.concatenate([o, o[:, ::-1]], 1)
        cv2.imwrite(f'{out}/T_Horse_ORM.png', cv2.resize((o * 255).astype(np.uint8), (half, half), interpolation=cv2.INTER_AREA))
    [paint(k) for k in names]; rest()


if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:] or list(COATS))
