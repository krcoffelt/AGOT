"""Turns the people of heroes/folk.py into heads for the battle: one mesh near, one lighter mesh for the middle
distance, and one 2048 x 1024 texture set each.

  python build.py all            every face (about a minute each; run several names per process)
  python build.py aldric,ned     only these

Writes Content/StrandData/head_NN.smesh and head_NN_mid.smesh, and Art/Textures/T_FaceNN_{BaseColor,Normal,ORM}.jpg,
numbered in FOLK order. ORM holds occlusion, roughness and, in place of metal, how solid a hair card is.

Atlas, in pixels from the top left: skin 0..1280 (face above 800, neck, mouth lining and eye sockets below),
eye 1280..1792 x 0..320, teeth 1792..2048 x 0..320, hair cards 1280..2048 x 320..1024 (seven locks and a row of lashes).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heroes')]
import hair as HR
from folk import *
from PIL import Image, ImageDraw, ImageFilter
import smesh

ART = os.path.join(HERE, '..', '..', 'unreal', 'Strand', 'Art', 'Textures')
W, H, SKIN_W, FACE_H = 2048, 1024, 1280, 800
SLIT = .909                     # the raw texture coordinate where the lips meet: greater is the lower lip
HEAD, NECK, JAW = 4, 3, 19      # joints; the rest are in Core/StrandExpressions.h and StrandGroom.h


# ------------------------------------------------------------------ texture layout
def _stretch(lo, hi, centre, width, gain):
    """More pixels where the features are."""
    x = np.linspace(lo, hi, 400)
    y = np.cumsum(1 + gain * bell(x - centre, width))
    return x, (y - y[0]) / (y[-1] - y[0])


ACROSS, DOWN = _stretch(.149, .818, .4835, .075, 3.2), _stretch(.641, .994, .868, .062, 2.2)


def place(raw):
    """Raw body texture coordinates to pixels in the atlas."""
    u, v = raw.T
    fit_ = lambda x, a, b, p, q: p + (x - a) / (b - a) * (q - p)
    out = np.zeros_like(raw)
    face = (u > .6) & (v > .1425)
    mouth, neck, left = (u > .6) & ~face, (u > .2) & (u <= .6), (u <= .08)
    right = (u > .08) & (u <= .2)
    out[face] = np.c_[6 + 1268 * np.interp(v[face], *ACROSS), 6 + 788 * np.interp(u[face], *DOWN)]
    out[neck] = np.c_[fit_(u[neck], .22, .54, 6, 660), fit_(v[neck], .98, .815, 808, 1018)]
    out[mouth] = np.c_[fit_(u[mouth], .755, .927, 680, 960), fit_(v[mouth], .138, .008, 808, 1018)]
    out[left] = np.c_[fit_(u[left], .010, .079, 980, 1120), fit_(v[left], .636, .544, 808, 1000)]
    out[right] = np.c_[fit_(u[right], .084, .153, 1130, 1270), fit_(v[right], .636, .544, 808, 1000)]
    return out


def raster(px, w=W, h=H):
    """Triangle number (or -1) and barycentric weights for every pixel."""
    who, bary = np.full((h, w), -1), np.zeros((h, w, 3), np.float32)
    for t, q in enumerate(px):
        lo, hi = np.floor(q.min(0)).astype(int), np.ceil(q.max(0)).astype(int) + 1
        x, y = np.meshgrid(np.arange(max(lo[0], 0), min(hi[0], w)), np.arange(max(lo[1], 0), min(hi[1], h)))
        a, b = q[1] - q[0], q[2] - q[0]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-9 or not x.size: continue
        dx, dy = x + .5 - q[0, 0], y + .5 - q[0, 1]
        s, r = (dx * b[1] - dy * b[0]) / det, (dy * a[0] - dx * a[1]) / det
        inside = (s >= -.001) & (r >= -.001) & (s + r <= 1.001)
        yy, xx = y[inside], x[inside]
        who[yy, xx] = t
        bary[yy, xx] = np.stack([1 - s - r, s, r], -1)[inside]
    return who, bary


def bleed(img, filled):
    """Carry the edge colours into the gaps so that small mips stay clean."""
    from scipy.ndimage import distance_transform_edt
    i = distance_transform_edt(~filled, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


# ------------------------------------------------------------------ the person, and the skin baked from the full material
def capture(name):
    """Builds the person, keeping strands as points instead of Blender curves. Returns the head and {layer: [strands]}."""
    strands = {}

    def keep(layer, roots, pts, *a, **k): strands.setdefault(layer.rstrip('0123456789'), []).append(G(np.asarray(pts, float)))
    HR.curves = keep
    reset()
    p, L = FOLK[name], look(name)
    s = Face(L['recipe'], L, 2, 1., seed=list(FOLK).index(name) + 4, mask=cut())
    s.level = 2
    clamp(s)
    s.raw = s.uv.copy()
    s.lines(L['lines'])
    for q in L['scars']: s.scar += stroke(s.v, s.n, q, .0008 * L['scar_depth'], .0015 * L['scar_depth'] ** .5, len(q) + int(q[0][0] * 1e4), .6)
    s.settle()
    s.object = s.mesh(skin_material(L))
    # the material keeps reading the body's own layout while the bake writes to the atlas
    px = place(s.raw.reshape(-1, 2)) / (W, H)
    layers = s.object.data.uv_layers
    layers[0].active_render = True
    atlas = layers.new(name='atlas')
    atlas.data.foreach_set('uv', np.c_[px[:, 0], 1 - px[:, 1]].astype(np.float32).ravel())
    layers.active = atlas
    assert layers[0].active_render
    none = [(1., None)]
    brows(s, none)
    s.sc = Scalp(s)
    h, b = p['hair'], p['beard']
    if h == 'shaved': cropped(s, none, .0022, 30000, stand=1., clump=0)
    if h in ('crop', 'bald'): cropped(s, none, .010, 34000, stand=.8, thin=float(h == 'bald'))
    if h in ('short', 'mop'): cropped(s, none, .024, 36000, stand=.4, clump=.55)
    if h in ('swept', 'long', 'tied'): cropped(s, none, .024, 40000, stand=.12, clump=.6)
    fall = dict(mop=(.055, 1.30), swept=(.085, 1.75), long=(.135, 1.15), tied=(.055, 2.1)).get(h)
    if fall: locks(s, none, *fall)
    if b == 'stubble': beard(s, none, .0035, 14000, 1.)
    if b == 'short': beard(s, none, .013, 26000, .5)
    if b == 'goatee':
        beard(s, none, .024, 9000, .5, chin=1)
        whiskers(s, none, .018)
    if b == 'moustache':
        beard(s, none, .003, 9000, 1.)
        whiskers(s, none, .030)
    if b == 'full': long_beard(s, none, 30000, .048, .020, .026)
    if b == 'long': long_beard(s, none, 34000, .082, .030, .040)
    return s, {k: np.concatenate(v) if len({x.shape[1] for x in v}) == 1 else v[0] for k, v in strands.items()}


def locks(s, mats, length, front, n=5200):
    """Hair that shows below a helmet: it leaves the skull at the brim and hangs outside the ears."""
    rng = s.rng
    a = rng.uniform(front, 2 * np.pi - front, n)
    y = 1.705 + rng.uniform(-.012, .014, n)
    e = np.arcsin(np.clip((y - s.sc.C[1]) / .10, -1, 1))
    d = np.stack([np.cos(e) * np.sin(a), np.sin(e), np.cos(e) * np.cos(a)], -1)
    root = s.sc.C + d * (s.sc.rad(d) + .002)[:, None]
    lock = noise(root * 1. + 21, 38, 2)
    L = length * (.72 + .55 * lock + rng.uniform(-.10, .10, n))
    q = grow(root, d, nrm(d * .35 + A(0, -1, 0)), L, 14, rng, grav=2.2, wob=.55, clump=.85, clumpn=70)
    t = np.linspace(0, 1, 14)[None]
    q[..., 0] += .005 * np.sin(t * 7 + lock[:, None] * 17) * t
    # hang outside skull, ears and cheeks
    flat = np.hypot(q[..., 0], q[..., 2] + .008)
    least = np.interp(q[..., 1], [1.55, 1.60, 1.66, 1.72], [.066, .078, .086, .078]) + rng.uniform(0, .005, (n, 1))
    k = np.maximum(1, least / np.maximum(flat, 1e-3))
    q[..., 0] *= k
    q[..., 2] = (q[..., 2] + .008) * k - .008
    lay('locks', q, mats, rng)


def bake(s):
    """Linear colour, roughness, occlusion and object-space normals of the full material, on the atlas."""
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 1
    sc.render.bake.margin = 0
    o, k = s.object, s.object.data.materials[0].node_tree
    b = next(n for n in k.nodes if n.type == 'BSDF_PRINCIPLED')
    link = lambda name: next(x.from_socket for x in k.links if x.to_node == b and x.to_socket.name == name)
    colour, rough = link('Base Color'), link('Roughness')
    out = next(n for n in k.nodes if n.type == 'OUTPUT_MATERIAL')
    em = k.nodes.new('ShaderNodeEmission')
    slot = k.nodes.new('ShaderNodeTexImage')
    for n in k.nodes: n.select = False
    slot.select = True
    k.nodes.active = slot
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    maps = {}
    for what in ('colour', 'rough', 'normal', 'ao'):
        im = bpy.data.images.new(what, W, H, float_buffer=True)
        im.colorspace_settings.name = 'Non-Color'
        slot.image = im
        if what in ('colour', 'rough'):
            k.links.new(colour if what == 'colour' else rough, em.inputs[0])
            k.links.new(em.outputs[0], out.inputs[0])
        elif what == 'normal':
            # wrinkles and lumps only: pores are finer than a pixel here, and the shader adds them
            last = link('Normal').node
            k.links.new(next(x.from_socket for x in k.links if x.to_node == last and x.to_socket.name == 'Normal'), b.inputs['Normal'])
            k.links.new(b.outputs[0], out.inputs[0])
        else: k.links.new(k.nodes.new('ShaderNodeBsdfDiffuse').outputs[0], out.inputs[0])      # the shape alone, many times faster
        sc.cycles.samples = 16 if what == 'ao' else 1
        kind = dict(colour='EMIT', rough='EMIT', normal='NORMAL', ao='AO')[what]
        bpy.ops.object.bake(type=kind, use_clear=True, margin=0, **(dict(normal_space='OBJECT') if what == 'normal' else {}))
        a = np.empty(W * H * 4, np.float32)
        im.pixels.foreach_get(a)
        maps[what] = a.reshape(H, W, 4)[::-1, :, :3]
    return maps


# ------------------------------------------------------------------ meshes
def low(s):
    """The base mesh's own triangles, resting on the finished surface. Vertices are split at texture seams."""
    base = Face(H0.FACE, {}, 0, 0, mask=cut())
    n = len(base.v)
    raw = base.uv.reshape(-1, 2)
    corner = base.f.ravel()
    fine_v, fine_uv = s.f.ravel(), s.raw.reshape(-1, 2)
    keep = fine_v < n
    fine_v, fine_uv = fine_v[keep], fine_uv[keep]
    order = np.argsort(fine_v, kind='stable')
    fine_v, fine_uv = fine_v[order], fine_uv[order]
    lo, hi = np.searchsorted(fine_v, np.arange(n)), np.searchsorted(fine_v, np.arange(n), 'right')
    uv = np.array([fine_uv[lo[i]:hi[i]][np.argmin(((fine_uv[lo[i]:hi[i]] - r) ** 2).sum(1))] for i, r in zip(corner, raw)])
    key, first, back = np.unique(np.c_[corner, np.round(uv, 5)], axis=0, return_index=True, return_inverse=True)
    f = back.ravel().reshape(-1, 3)
    vi, raw = corner[first], uv[first]
    v = s.v[vi]
    # nothing below the gorget, and turn quads' slivers away
    f = f[(v[f][:, :, 1].max(1) > 1.43) & (np.abs(v[f][:, :, 0]).max(1) < np.interp(v[f][:, :, 1].min(1), [1.42, 1.50], [.066, .10]))]
    used, f = np.unique(f, return_inverse=True)
    return v[used], s.n[vi][used], f.reshape(-1, 3), raw[used]


def face_weights(s, v, n, raw):
    """How each point follows the expression joints. Rows of 64."""
    X, Y, Z = v.T
    ax, m, e = np.abs(X), s.mouth, EYE
    w = np.zeros((len(v), 64))
    front = sstep(.01, .05, Z)
    lining = (raw[:, 0] > .6) & (raw[:, 1] < .1425)
    socket = raw[:, 0] < .2
    skin = ~lining & ~socket
    lower = np.where(lining, n[:, 1] > 0, raw[:, 0] > SLIT)
    # the jaw: whole below the lips, thinning up the cheek and back towards the ear and throat
    cheek = sstep(m + .034, m - .012, Y - .22 * np.maximum(ax - .03, 0))
    split = np.where(lower, 1., 0.)
    by_lips = sstep(.034, .022, ax) * sstep(s.lipz - .03, s.lipz - .012, Z)
    jaw = (cheek * (1 - by_lips) + split * by_lips) * sstep(-.004, .040, Z) * sstep(s.chin - .032, s.chin - .010, Y)
    jaw = np.where(lining, split * sstep(-.01, .04, Z), np.where(socket, 0, jaw))
    lip = bell(X, .020) * bell(Y - m, .013) * sstep(s.lipz - .022, s.lipz - .008, Z)
    w[:, 20] = lip * ~lower
    w[:, 21] = lip * lower * jaw
    w[:, JAW] = np.maximum(jaw - w[:, 21], 0)
    for k, sg in enumerate((-1, 1)):
        side = X * sg > 0
        x = np.where(side, ax, 1.)
        c, R = s.eye[sg]
        w[:, 22 + k] = .75 * bell(x - .025, .009) * bell(Y - m, .011) * front
        w[:, 26 + k] = .70 * bell(x - .043, .016) * bell(Y - 1.637, .014) * front
        w[:, 24 + k] = .85 * bell(x - .020, .012) * bell(Y - 1.690, .011) * front
        w[:, 38 + k] = .75 * bell(x - .043, .012) * bell(Y - 1.690, .011) * front
        w[:, 34 + k] = .85 * bell(x - (s.nose[0] + .014), .007) * bell(Y - s.nose[1] + .004, .009) * sstep(.075, .092, Z)
        w[:, 36 + k] = .55 * bell(x - .031, .014) * bell(Y - 1.648, .007) * front
        d = np.linalg.norm((v - c) * A(.85, 1, .7), axis=1)
        close = np.where(side, sstep(R + .010, R + .0015, d), 0) * sstep(R, R * .72, np.abs(x - .0317)) * (Z > c[2] - .004)
        up = Y > c[1] - .0012
        lid = close * np.where(up, sstep(c[1] + .0135, c[1] + .0055, Y), sstep(c[1] - .0125, c[1] - .0055, Y))
        w[:] *= (1 - lid)[:, None]
        w[:, 28 + k], w[:, 30 + k] = lid * up, lid * ~up
    total = w.sum(1)
    w /= np.maximum(total, 1)[:, None]
    rest = 1 - w.sum(1)
    neck = sstep(1.575, 1.500, Y) * sstep(.085, .055, Z + .4 * np.maximum(1.55 - Y, 0))
    w[:, NECK], w[:, HEAD] = rest * neck, rest * (1 - neck)
    return w


def hair_weights(points, along, skin, groups):
    """points, their distance from the root, the skin's weights at the root, and which springs they hang from."""
    w = skin.copy()
    a = np.arctan2(points[:, 0], points[:, 2] + .012)
    if groups == 'lip':
        k = np.where(points[:, 0] < 0, 62, 63)
        t = .8 * sstep(.004, .016, along)
        w *= (1 - t)[:, None]
        w[np.arange(len(w)), k] += t
        return w
    first, step, start, count = (1.39, .70, 40, 6) if groups == 'hair' else (-1.16, .58, 52, 5)
    if groups == 'hair': a = np.where(a < 1.39 - .35, a + 2 * np.pi, a)
    k = np.clip((a - first) / step, 0, count - 1.001)
    if groups == 'hair': loose, tip = sstep(1.662, 1.640, points[:, 1]), sstep(1.612, 1.585, points[:, 1])
    else: loose, tip = sstep(.006, .022, along), sstep(.028, .055, along)
    i, f = k.astype(int), k - k.astype(int)
    w *= (1 - loose)[:, None]
    r = np.arange(len(w))
    for g, share in ((i, 1 - f), (i + 1, f)):
        w[r, start + 2 * g] += loose * share * (1 - tip)
        w[r, start + 2 * g + 1] += loose * share * tip
    return w


def cards(q, count, width, normal, kinds, seg, rng):
    """Some strands, spread evenly over the roots, each widened into a strip with a lock painted on it."""
    r = q[:, 0]
    pick = [int(rng.integers(len(r)))]
    d = np.linalg.norm(r - r[pick[0]], axis=1)
    while len(pick) < min(count, len(r)):
        i = int(np.argmax(d))
        pick.append(i)
        d = np.minimum(d, np.linalg.norm(r - r[i], axis=1))
    tree, at = cKDTree(r), np.linspace(0, q.shape[1] - 1, seg + 1)
    V, F, T, S, R = [], [], [], [], []
    for i in pick:
        near = tree.query(r[i], k=min(12, len(r)))[1]
        c = .4 * q[near].mean(0) + .6 * q[i]
        c = np.stack([np.interp(at, np.arange(len(c)), c[:, j]) for j in range(3)], 1)
        n = normal(c)
        t = nrm(np.gradient(c, axis=0))
        side = nrm(np.cross(t, n))
        turn = rng.normal(0, .30)
        side = nrm(side * np.cos(turn) + np.cross(t, side) * np.sin(turn))
        w = width * rng.uniform(.8, 1.25) * np.linspace(1., .8, seg + 1)[:, None]
        k, base = kinds[int(rng.integers(len(kinds)))], len(V) * 2 * (seg + 1)
        u = np.array([(k + .04) / 8, (k + .96) / 8]) * 768 + 1280
        if rng.random() < .5: u = u[::-1]
        y = 1022 - np.linspace(0, 1, seg + 1) * 700
        V.append(np.stack([c - side * w / 2, c + side * w / 2], 1).reshape(-1, 3))
        T.append(np.stack([np.tile(u, seg + 1), np.repeat(y, 2)], 1))
        S.append(np.repeat(np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))], 2))
        R.append(np.repeat(r[i][None], 2 * (seg + 1), 0))
        for j in range(seg): a = base + 2 * j; F += [[a, a + 1, a + 3], [a, a + 3, a + 2]]
    return [np.concatenate(x) for x in (V, T, S, R)] + [np.array(F)]


def eyeball_mesh(c, R, rings, around):
    """The visible front of an eye with a raised cornea; textured straight on, 26 mm across."""
    a = np.linspace(0, 1.25, rings + 1)[1:]
    th = np.arange(around) / around * 2 * np.pi
    r, z = np.sin(a) * R, np.cos(a) * R
    z = z + .0010 * np.clip(1 - (r / .0066) ** 2, 0, 1)
    p = np.concatenate([[[0, 0, R + .0010]], np.stack([np.outer(r, np.cos(th)), np.outer(r, np.sin(th)), np.repeat(z[:, None], around, 1)], -1).reshape(-1, 3)])
    j, f = np.arange(around), []
    f.append(np.stack([0 * j, 1 + j, 1 + (j + 1) % around], 1))
    for i in range(rings - 1):
        b = 1 + i * around
        k = (j + 1) % around
        f += [np.stack([b + j, b + around + j, b + around + k], 1), np.stack([b + j, b + around + k, b + k], 1)]
    n = nrm(p)
    px = np.c_[1536 + p[:, 0] / .026 * 500, 160 - p[:, 1] / .026 * 312]
    return p + c, n, np.concatenate(f), px


def teeth(s, seg):
    """An arc behind each lip, seen only when the mouth opens."""
    parts = []
    for up in (1, 0):
        a = np.linspace(-1.05, 1.05, seg + 1)
        x, z = np.sin(a) * .0235, s.lipz - .0135 - .026 * (1 - np.cos(a)) - .0015 * (1 - up)
        top, bottom = (s.mouth + .0095, s.mouth + .0004) if up else (s.mouth - .0010, s.mouth - .0100)
        v = np.concatenate([np.c_[x, 0 * x + top, z], np.c_[x, 0 * x + bottom, z]])
        n = nrm(np.c_[np.tile(np.sin(a), 2), np.zeros(2 * seg + 2), np.tile(np.cos(a), 2)])
        j, m = np.arange(seg), seg + 1
        f = np.concatenate([np.c_[j, m + j, m + j + 1], np.c_[j, m + j + 1, j + 1]])
        px = np.c_[np.tile(np.linspace(1796, 2044, m), 2), np.repeat([6, 154] if up else [314, 166], m)]
        parts.append((v, n, f, px, HEAD if up else JAW))
    return parts


def pack(v, n, f, px, w, shade=1.):
    """To the game's vertex layout, with the four strongest joints."""
    o = np.argsort(-w, 1)[:, :4]
    g = np.take_along_axis(w, o, 1)
    g[g < .02] = 0
    g /= g.sum(1, keepdims=True)
    e = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    flip = (e * n[f].mean(1)).sum(1) < 0      # wind every triangle to agree with its normals
    f = np.where(flip[:, None], f[:, ::-1], f)[(e ** 2).sum(1) > 1e-18]
    return np.c_[v, n, px / (W, H), np.where(g > 0, o, 0), g, np.broadcast_to(shade, len(v))], f


def thinner(v, f, target):
    """Fewer triangles for the middle distance. Returns indices of the kept points and new triangles."""
    me = bpy.data.meshes.new('t')
    same, back = np.unique(np.round(v, 6), axis=0, return_inverse=True)
    back = back.ravel()
    g = back[f]
    ok = (g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 0] != g[:, 2])
    me.from_pydata(same.tolist(), [], g[ok].tolist())
    o = bpy.data.objects.new('t', me)
    bpy.context.scene.collection.objects.link(o)
    # save the triangles for the eyes, nose and mouth
    group = o.vertex_groups.new(name='keep')
    front = sstep(.03, .08, same[:, 2]) * sstep(1.555, 1.575, same[:, 1]) * sstep(1.715, 1.695, same[:, 1])
    for i, x in enumerate(front): group.add([i], float(1 - .8 * x), 'REPLACE')
    m = o.modifiers.new('d', 'DECIMATE')
    m.ratio, m.vertex_group, m.vertex_group_factor = target / len(f), 'keep', .35
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    e.calc_loop_triangles()
    p = np.array([x.co[:] for x in e.vertices])
    t = np.array([x.vertices[:] for x in e.loop_triangles])
    bpy.data.objects.remove(o)
    return p, t


def meshes(s, strands, mid, fine=1.):
    """All of one head as (vertices, triangles) in the game's layout. fine: narrower locks, and more of them."""
    v, n, f, raw = low(s)
    skin = face_weights(s, v, n, raw)
    out = []
    tree = cKDTree(v)
    if mid:
        lining = raw[f][:, :, 0].min(1) < .2
        lining |= (raw[f][:, :, 1].max(1) < .1425) & (raw[f][:, :, 0].min(1) > .6)
        outer = f[~lining]
        p, t = thinner(v, outer, 2300)
        # each triangle takes all its texture coordinates from one side of the seam round the neck
        px0, at_neck = place(raw), raw[:, 0] < .6
        zone = np.unique(outer)
        centre_neck = at_neck[zone[cKDTree(v[zone]).query(p[t].mean(1))[1]]]
        pick = np.zeros(t.shape, int)
        for side in (True, False):
            own = zone[at_neck[zone] == side]
            pick[centre_neck == side] = own[cKDTree(v[own]).query(p[t[centre_neck == side]])[1]]
        points, first, back = np.unique(np.c_[t.ravel(), pick.ravel()], axis=0, return_index=True, return_inverse=True)
        own = points[:, 1]
        out.append(pack(p[points[:, 0]], n[own], back.ravel().reshape(-1, 3), px0[own], skin[own]))
    else: out.append(pack(v, n, f, place(raw), skin))
    for k, sg in enumerate((-1, 1)):
        p, m, t, px = eyeball_mesh(*s.eye[sg], *((3, 8) if mid else (9, 24)))
        w = np.zeros((len(p), 64))
        w[:, 32 + k] = 1
        out.append(pack(p, m, t, px, w))
    if not mid:
        for p, m, t, px, joint in teeth(s, 10):
            w = np.zeros((len(p), 64))
            w[:, joint] = 1
            out.append(pack(p, m, t, px, w))
    rng = np.random.default_rng(8)
    soft = lambda c: n[tree.query(c)[1]]
    every, wispy = list(range(5)), [5, 6]
    b = s.style['beard']
    layers = dict(brow=(60, .0031, 2, wispy, None), locks=(330, .0085, 6, every, 'hair'), moust=(240, .0042, 4, every, 'lip'),
                  beard=dict(goatee=(420, .0055, 4), full=(800, .0085, 5), long=(850, .0095, 6)).get(b, (0, 0, 0)) + (every, 'beard'))
    for name, (count, width, seg, kinds, groups) in layers.items():
        if name not in strands or not count: continue
        q = strands[name]
        if name != 'brow': count, width, seg = int(count * fine ** 1.35), width / fine, seg + int(fine > 1.3)
        if mid:
            if name == 'brow': continue
            count, width, seg = max(1, int(count * .34)), width * 1.9, max(2, seg // 2)
        p, px, along, root, t = cards(q, count, width, soft, kinds, seg, rng)
        near = tree.query(root)[1]
        base = skin[near] if name != 'locks' else np.eye(64)[np.full(len(p), HEAD)]
        w = hair_weights(p, along, base, groups) if groups else base
        out.append(pack(p, soft(p), t, px, w, .72 + .28 * sat(along / max(along.max(), 1e-3) * 2)))
    if not mid:
        p, px, t, w = lashes_mesh(s, rng)
        out.append(pack(p, soft(p), t, px, w))
    v, f = smesh.merge(*out)
    if mid:
        # the crowd's animation has no face joints
        near_head = v[:, smesh.JOINT] >= JAW
        v[:, smesh.JOINT] = np.where(near_head, HEAD, v[:, smesh.JOINT])
    return v, f


def lashes_mesh(s, rng):
    """Two strips an eye, following the lid's edge."""
    P, T, F, Q = [], [], [], []
    for k, sg in enumerate((-1, 1)):
        c, R = s.eye[sg]
        near = np.where((np.linalg.norm(s.v - c, axis=1) < R + .0022) & (s.v[:, 2] > c[2] + .002))[0]
        for up in (1, -1):
            row = []
            for x in np.linspace(c[0] - R * .72, c[0] + R * .72, 13):
                h = near[(np.abs(s.v[near, 0] - x) < .0009) & ((s.v[near, 1] - c[1] + .0012) * up > -.001)]
                if len(h) < 3: continue
                r = np.linalg.norm(s.v[h] - c, axis=1)
                h = h[r < r.min() + .0012]
                row.append(s.v[h[np.argmin(s.v[h, 1] * up)]])
            if len(row) < 5: continue
            row = np.stack([gaussian_filter1d(np.array(row)[:, j], 1) for j in range(3)], 1)
            t = np.linspace(-1, 1, len(row))
            tip = row + nrm(np.c_[t * .6, np.full(len(row), .45 * up), np.ones(len(row))]) * (.0068 if up > 0 else .0040)
            a = sum(len(x) for x in P)
            m = len(row)
            P.append(np.concatenate([row, tip]))
            u = 1280 + 768 * (7 + np.linspace(.04, .96, m)) / 8
            T.append(np.c_[np.tile(u, 2), np.repeat([1020, 326], m)])
            j = a + np.arange(m - 1)
            F.append(np.concatenate([np.c_[j, j + 1, j + m + 1], np.c_[j, j + m + 1, j + m]]))
            w = np.zeros((2 * m, 64))
            w[:, (28 if up > 0 else 30) + k] = 1
            Q.append(w)
    return np.concatenate(P), np.concatenate(T), np.concatenate(F), np.concatenate(Q)


# ------------------------------------------------------------------ textures
def lock_maps(seed, S=2):
    """Seven tapering locks and one row of lashes: coverage, and light and dark hairs. Roots at the bottom."""
    w, h = 768 * S, 704 * S
    al, co = Image.new('L', (w, h), 0), Image.new('L', (w, h), 120)
    da, dc = ImageDraw.Draw(al), ImageDraw.Draw(co)
    rng = np.random.default_rng(seed)
    cell = w // 8
    for c in range(8):
        lash = c == 7
        n = 15 if lash else (40, 36, 32, 38, 34, 15, 12)[c]
        for i in range(n):
            r0 = (i + .5) / n * .80 + .10 + rng.normal(0, .012)
            tip = .5 + (r0 - .5) * (.98 if lash else rng.uniform(.30, .80)) + rng.normal(0, .02 if lash else .05)
            length = rng.uniform(.70, .99)
            t = np.linspace(0, 1, 22)
            x = (c + r0 + (tip - r0) * t ** 1.4 + rng.normal(0, .05) * np.sin(t * np.pi)) * cell
            y = h - 1 - t * length * (h - 6)
            shade = int(np.clip(rng.normal(130, 40), 40, 240))
            for a in range(21):
                wide = max(1, int(round((5.5 if lash else 4.6) * S * (1 - .78 * t[a]) * .8)))
                line = [(x[a], y[a]), (x[a + 1], y[a + 1])]
                da.line(line, fill=int(255 * (1 - .30 * t[a])), width=wide)
                dc.line(line, fill=int(shade * (.60 + .40 * t[a])), width=wide + 2)
    # roots fade in, so that no card starts with a hard edge
    al = Image.fromarray((np.asarray(al, np.float32) * np.where(np.arange(w)[None] < 7 * cell, sstep(h - 1, h * .88, np.arange(h))[:, None], 1)).astype(np.uint8))
    size = (768, 704)
    return np.asarray(al.resize(size, Image.LANCZOS), np.float32) / 255, np.asarray(co.filter(ImageFilter.GaussianBlur(1)).resize(size, Image.LANCZOS), np.float32) / 128


def eye_map(iris, seed):
    """The eye straight on: wet white with veins, fibred iris, dark rim, and the shade of the upper lid."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:320, 0:512]
    X, Y = (x + .5 - 256) / 500 * 26, (160 - y - .5) / 312 * 26      # millimetres
    r, th = np.hypot(X, Y), np.arctan2(Y, X)
    p = np.stack([np.cos(th) * 3, np.sin(th) * 3, r * .35], -1).reshape(-1, 3)
    fibre = noise(p + seed, 6., 4).reshape(r.shape)
    c = np.stack([np.interp(r + fibre * .5, [2.0, 2.9, 4.3, 5.4, 6.1], [q[j] for q in iris] + [.02]) for j in range(3)], -1) * (.52 + .62 * fibre)[..., None]
    c *= sstep(1.75, 2.1, r)[..., None] * .98 + .012
    blot = noise(np.stack([X, Y, 0 * X], -1).reshape(-1, 3) + 5, .7, 5).reshape(r.shape)
    vein = sstep(.045, 0., np.abs(blot)) * sstep(7.2, 11.5, r)
    white = mix(np.array((.50, .455, .415)), np.array((.42, .27, .22)), sstep(7, 12.5, r)[..., None])
    white = mix(white, np.array((.40, .09, .07)), .5 * vein[..., None])
    c = mix(c, white, sstep(5.6, 6.5, r)[..., None])
    lid = mix(.42, 1., sstep(5.4, 1.2, Y)) * mix(.75, 1., sstep(-6.0, -3.6, Y))
    return c * lid[..., None], np.where(r < 6.4, .05, .16)


def ink(size, texel, tree, q, colour, base, amount, wide=1.):
    """Draws strands onto the skin where they lie: for each point, the nearest pixel of the surface."""
    m = q.shape[1]
    d, i = tree.query(q.reshape(-1, 3), workers=2)
    p = texel[i].reshape(len(q), m, 2)
    im = Image.new('L', (size[0] * 2, size[1] * 2), 0)
    dr = ImageDraw.Draw(im)
    for a in p:
        if np.abs(np.diff(a, axis=0)).max() < 40: dr.line([(float(x) * 2, float(y) * 2) for x, y in a], fill=255, width=max(1, int(2 * wide)))
    k = np.asarray(im.resize(size, Image.BOX), np.float32)[..., None] / 255 * amount
    return base * (1 - k) + colour * k


def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)


TONES = [(1.55, 2.15), (1.68, 2.20), (1.49, 2.12), (1.74, 2.48), (1.60, 2.45), (1.53, 2.32), (1.64, 2.10)]      # sallow to rosy to wind-burnt


def complexion(c, on, index):
    """Pale northern skin. The baked skin reflects 2.4 times as much red as green; real skin about 1.5 times, and a low
    sun adds its own red. Keeps the blotches, lips and scars, a little calmer."""
    rng = np.random.default_rng(700 + index)
    grey = np.array((.2126, .7152, .0722))
    mid = np.median(c[on], 0)
    dark = sstep(.12, .06, mid @ grey)
    green, blue = TONES[index % len(TONES)] * rng.uniform(.96, 1.04, 2)
    green, blue = mix(green, 1.72, dark), mix(blue, 2.7, dark)
    safe = np.maximum(c, 1e-4)
    rg = green * (safe[..., 0] / safe[..., 1] / (mid[0] / mid[1])) ** .80
    rb = blue * (safe[..., 0] / safe[..., 2] / (mid[0] / mid[2])) ** .80
    red = (c @ grey) * mix(rng.uniform(.88, 1.24), 1.15, dark) / (grey[0] + grey[1] / rg + grey[2] / rb)
    return np.stack([red, red / rg, red / rb], -1)


def textures(s, strands, maps, name, index, tag=None):
    v, n, f, raw = low(s)
    px = place(raw)[f]
    who, bary = raster(px)
    on = who >= 0
    baked = maps['ao'].sum(-1) > 0
    on &= maps['colour'].sum(-1) > 0
    colour, rough, ao, bent = maps['colour'].copy(), maps['rough'][..., 0].copy(), maps['ao'][..., 0].copy(), maps['normal'] * 2 - 1
    # hair lying on the skin: brows, stubble, and the short hair at the temples and under beards
    t, b = who[on], bary[on]
    where = (v[f[t]] * b[..., None]).sum(1)
    yx = np.argwhere(on)
    face = yx[:, 1] < SKIN_W
    tree, texel = cKDTree(where[face]), yx[face][:, ::-1].astype(float) + .5
    hue = np.array(SCALP[FOLK[name]['color']])
    rng = np.random.default_rng(index)
    colour = np.where(on[..., None], complexion(colour, on, index), colour)
    if s.style['beard'] in ('full', 'long', 'goatee', 'short', 'moustache'):
        # the shadow of the beard itself, so that skin never shines between its locks
        for layer in ('beard', 'moust'):
            if layer not in strands: continue
            under = strands[layer]
            under = under[:, :max(3, under.shape[1] // 3)][:, np.linspace(0, max(3, under.shape[1] // 3) - 1, 3).astype(int)]
            under = ink((W, H), texel, tree, under, np.ones(1), np.zeros((H, W, 1)), 1., wide=5)[..., 0]
            under = np.asarray(Image.fromarray((under * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255
            colour = colour * (1 - .82 * under) + hue * .60 * .82 * under
    for layer, amount in (('comb', .80), ('beard', .80), ('brow', .55)):
        if layer not in strands: continue
        q = strands[layer]
        if layer == 'beard' and s.style['beard'] in ('full', 'long', 'goatee'): q = q[:, :max(3, q.shape[1] // 3)]
        q = q[:, np.linspace(0, q.shape[1] - 1, 5).astype(int)]
        part = rng.integers(0, 3, len(q))
        for k, tone in enumerate((.55, .85, 1.25)):
            colour = ink((W, H), texel, tree, q[part == k], hue * tone * (.75 if layer == 'brow' else 1), colour, amount)
    # normals relative to the light mesh, in the very frame that BUMP rebuilds in the shader
    P, U = v[f], px / (W, H)
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    face_n = np.cross(e1, e2)
    d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
    area = (face_n ** 2).sum(1, keepdims=True).clip(1e-16)
    ga, gb = np.cross(e2, face_n) / area, np.cross(face_n, e1) / area
    gu, gv = ga * d1[:, :1] + gb * d2[:, :1], ga * d1[:, 1:] + gb * d2[:, 1:]
    N = nrm((n[f[t]] * b[..., None]).sum(1))
    flat = lambda g: g[t] - N * (g[t] * N).sum(1, keepdims=True)
    Tu, Tv = flat(gu), flat(gv)
    big = np.sqrt(np.maximum((Tu ** 2).sum(1), (Tv ** 2).sum(1))).clip(1e-9)[:, None]
    frame = np.stack([Tu / big, Tv / big, N], -1)
    real = nrm(np.stack([bent[on][:, 0], bent[on][:, 2], -bent[on][:, 1]], -1))      # Blender's axes to the game's
    ok = np.abs(np.linalg.det(frame)) > .05
    local = np.tile(A(0., 0., 1.), (len(t), 1))
    local[ok] = np.linalg.solve(frame[ok], real[ok][..., None])[..., 0]
    local[local[:, 2] < .15] = A(0, 0, 1)
    normal = np.zeros((H, W, 3))
    normal[..., 2] = 1
    normal[on] = nrm(local * A(.6, .6, 1))
    lining = np.zeros((H, W), bool)
    lining[800:, 668:972] = True
    colour[lining] = colour[lining] * (.42, .16, .15)
    keep = np.zeros((H, W), bool)
    keep[:, :SKIN_W] = True
    for m in (colour, rough, ao, normal): m[keep] = bleed(m, on)[keep]
    # the parts that are drawn rather than baked
    c, r = eye_map(IRIS[s.look['iris']], index)
    colour[:320, 1280:1792], rough[:320, 1280:1792], ao[:320, 1280:1792] = c, r, 1
    x = np.arange(256)
    gap = np.abs((x / 256 * 11) % 1 - .5) * 2
    tooth = (np.array((.46, .39, .27)) * (1 - .30 * s.look['lines'])) * (1 - .8 * sstep(.86, 1., gap))[None, :, None] * sstep(0, 40, np.minimum(np.arange(320), 319 - np.arange(320)))[:, None, None] ** .5
    colour[:320, 1792:], rough[:320, 1792:], ao[:320, 1792:] = tooth, .22, .8
    solid, strand = lock_maps(index + 3)
    colour[320:, 1280:] = hue * np.clip(strand, .15, 1.9)[..., None] ** 1.1 * (1.32, 1.28, 1.23)
    colour[320:, 1280 + 672:] = (.012, .009, .008)
    rough[320:, 1280:], ao[320:, 1280:] = .46, 1
    alpha = np.ones((H, W))
    alpha[320:, 1280:] = solid
    save = lambda im, kind, q: im.save(os.path.join(ART, f'T_Face{tag or format(index, "02d")}_{kind}.jpg'), quality=q, subsampling=0)
    byte = lambda z: Image.fromarray((np.clip(z, 0, 1) * 255 + .5).astype(np.uint8))
    save(byte(srgb(colour)), 'BaseColor', 90)
    save(byte(normal * .5 + .5).resize((W // 2, H // 2), Image.BOX), 'Normal', 92)
    save(byte(np.stack([ao, rough, alpha], -1)), 'ORM', 88)


def build(name):
    index = list(FOLK).index(name)
    s, strands = capture(name)
    s.style = FOLK[name]
    if not os.environ.get('MESH_ONLY'): textures(s, strands, bake(s), name, index)
    for mid in (False, True):
        v, f = meshes(s, strands, mid)
        smesh.write(f'head_{index:02d}' + '_mid' * mid, v, f)
        print(name, index, 'mid' if mid else 'near', len(v), 'points', len(f), 'triangles', flush=True)


if __name__ == '__main__':
    for who in FOLK if sys.argv[1] == 'all' else sys.argv[1].split(','): build(who)
