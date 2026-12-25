"""Surfaces for the armoury: worn steel, forged iron, brass, ash wood, leather, cord, painted planks and cloth.

They read three marks that forge.py leaves on the shapes: edge (ground bright), hand (greased dark by use) and plank.
"""
import math
import bpy


class Nodes:
    """a small helper for writing shader graphs as expressions"""
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear(); s.out = s.t.nodes.new('ShaderNodeOutputMaterial')
    def put(s, sock, v):
        if v is None: return
        if hasattr(v, 'outputs'): v = v.outputs[0]
        if hasattr(v, 'is_output'): s.t.links.new(v, sock); return
        sock.default_value = (*v, 1) if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA' else v
    def n(s, kind, *a, i={}, **k):
        x = s.t.nodes.new('ShaderNode' + kind); [setattr(x, q, v) for q, v in k.items()]; [s.put(x.inputs[q], v) for q, v in enumerate(a)]; [s.put(x.inputs[q], v) for q, v in i.items()]; return x
    def math(s, op, a, b=None, clamp=False): return s.n('Math', a, b, operation=op, use_clamp=clamp).outputs[0]
    def add(s, *a): r = a[0]; [r := s.math('ADD', r, q) for q in a[1:]]; return r
    def mul(s, *a): r = a[0]; [r := s.math('MULTIPLY', r, q) for q in a[1:]]; return r
    def sub(s, a, b): return s.math('SUBTRACT', a, b)
    def max(s, *a): r = a[0]; [r := s.math('MAXIMUM', r, q) for q in a[1:]]; return r
    def inv(s, a): return s.math('SUBTRACT', 1., a)
    def step(s, a, b, x): return s.n('MapRange', i={'Value': x, 'From Min': a, 'From Max': b}, interpolation_type='SMOOTHSTEP').outputs[0]
    def mix(s, f, a, b, mode='MIX'): x = s.t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode; s.put(x.inputs[0], f); s.put(x.inputs[6], a); s.put(x.inputs[7], b); return x.outputs[2]
    def attr(s, name): return s.n('Attribute', attribute_name=name).outputs['Fac']
    def where(s, scale=(1, 1, 1), turn=(0, 0, 0), shift=None):
        """object position (item x, -z, y), stretched"""
        p = s.n('TexCoord').outputs['Object']; p = s.n('VectorMath', p, shift, operation='ADD').outputs[0] if shift is not None else p; m = s.n('Mapping', i={'Vector': p}); m.inputs['Scale'].default_value = scale; m.inputs['Rotation'].default_value = turn; return m.outputs[0]
    def noise(s, scale, detail=5, rough=.6, at=None, twist=0.): return s.n('TexNoise', i={'Vector': at if at is not None else s.where(), 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': twist}).outputs[0]
    def bump(s, h, dist, strength=1., normal=None): return s.n('Bump', i={'Height': h, 'Distance': dist, 'Strength': strength, 'Normal': normal}).outputs[0]
    def hollow(s, d=.006): return s.inv(s.n('AmbientOcclusion', i={'Distance': d}, samples=6).outputs['AO'])
    def worn(s, r=.0012): b = s.n('Bevel', i={'Radius': r}, samples=6).outputs[0]; g = s.n('NewGeometry').outputs['Normal']; return s.step(.004, .10, s.inv(s.n('VectorMath', b, g, operation='DOT_PRODUCT').outputs['Value']))
    def scratches(s, turn, scale, width): x = s.n('TexNoise', i={'Vector': s.where((scale, scale * .035, scale), turn), 'Scale': 1., 'Detail': 2, 'Roughness': .5}).outputs[0]; return s.step(width, 0., s.math('ABSOLUTE', s.sub(x, .5)))
    def done(s, **k): s.put(s.out.inputs[0], s.n('BsdfPrincipled', i={q.replace('_', ' '): v for q, v in k.items()})); return s.m


def scaled(c, f): return tuple(min(1., x * f) for x in c)

def steel(name, base=(.50, .50, .49), rough=.24, rust=.25, scale=0., grime=.6, hammer=0., dents=.35, ripple=0.):
    """ground steel. scale > 0 leaves black forge scale everywhere but the sharpened edge"""
    k = Nodes(name); big = k.noise(13, 6, .62); mid = k.noise(80, 6, .65); fine = k.noise(650, 4, .6); edge = k.attr('edge'); edge = k.step(.38, .62, k.add(edge, k.mul(k.sub(mid, .5), .9), k.mul(k.sub(big, .5), .5))); worn = k.worn(.0011); hollow = k.hollow()
    grind = k.noise(1., 4, .7, k.where((60, 900, 900))); hatch = k.n('TexNoise', i={'Vector': k.where((90, 90, 1500), (0, .35, 0)), 'Scale': 1., 'Detail': 3}).outputs[0]
    scr = k.mul(k.max(k.scratches((.4, .7, .3), 420, .012), k.scratches((-.6, .2, 1.2), 300, .009), k.scratches((1.2, -.5, -.6), 500, .010)), k.step(.42, .62, k.noise(38, 4)))
    ru = k.math('MULTIPLY', k.add(k.step(.50, .70, k.add(k.mul(mid, .55), k.mul(big, .48))), k.mul(k.step(.15, .65, hollow), .8)), rust, True); ru = k.mul(ru, k.inv(k.mul(k.max(worn, edge), .85)))
    dirt = k.math('MULTIPLY', k.add(k.step(.18, .75, hollow), k.mul(k.step(.48, .72, big), k.step(.35, .65, mid), .35)), grime, True)
    c = k.mix(k.step(.3, .7, grind), scaled(base, .90), scaled(base, 1.08)); met = 1.
    if ripple: q = k.noise(9, 7, .62, k.where((2.6, 1., .55)), 1.6); c = k.mix(k.mul(k.step(.35, .95, k.math('ABSOLUTE', k.math('SINE', k.mul(q, 95.)))), ripple), c, scaled(base, 2.1))      # the folded, smoky pattern of the old dragon-forged blades
    ro = k.add(rough, k.mul(k.sub(mid, .5), .26), k.mul(k.sub(hatch, .5), .10))
    if scale:
        skin = k.math('MULTIPLY', k.mul(k.inv(k.max(edge, k.mul(worn, .9))), k.step(.70, .50, k.add(k.mul(mid, .5), k.mul(big, .5)))), scale, True); c = k.mix(skin, c, k.mix(mid, (.022, .021, .021), (.075, .070, .066))); ro = k.add(ro, k.mul(skin, .24)); met = k.inv(k.mul(skin, .35))
    c = k.mix(k.mul(k.max(worn, edge), .6), c, scaled(base, 1.55)); c = k.mix(k.mul(scr, .30), c, scaled(base, 1.5)); c = k.mix(ru, c, k.mix(k.step(.35, .65, fine), (.070, .028, .012), (.19, .078, .028))); c = k.mix(k.mul(dirt, .75), c, (.022, .017, .012))
    met = k.mul(met, k.inv(k.max(k.mul(ru, .92), k.mul(dirt, .55)))); ro = k.max(k.math('ADD', k.add(ro, k.mul(ru, .45)), k.mul(dirt, .30), True), .13)
    h = k.add(k.mul(big, .8), k.mul(mid, .06)); 
    if hammer: h = k.add(h, k.mul(k.n('TexVoronoi', i={'Vector': k.where(), 'Scale': 85., 'Smoothness': .7}, feature='SMOOTH_F1').outputs['Distance'], hammer))
    h = k.mul(h, k.inv(k.mul(edge, .93))); b = k.bump(h, .0026 * dents, .7); b = k.bump(k.sub(k.mul(ru, fine, .6), k.add(k.mul(scr, .35), k.mul(grind, .06))), .00012, .8, b); return k.done(Base_Color=c, Metallic=met, Roughness=ro, Normal=b, Anisotropic=.25)

def wood(name, dark=(.10, .058, .030), light=(.30, .195, .11), grey=.35, stretch=.05, dirt=.5, polish=.25):
    """split timber with the grain along y; pale where new, grey where weathered, dark and smooth where held"""
    k = Nodes(name); sh = k.n('CombineXYZ', k.mul(k.attr('plank'), 3.7), k.mul(k.attr('plank'), 1.9), k.mul(k.attr('plank'), 7.1)); at = k.where((1, 1, stretch), shift=sh); g = k.noise(62, 9, .66, at, .5); ring = k.math('FRACT', k.mul(k.noise(9, 3, .5, k.where((1, 1, .10), shift=sh), .3), 11.)); ring = k.mul(k.step(0, .75, ring), k.step(1., .92, ring)); pore = k.step(.60, .72, k.noise(900, 2, .5, k.where((1, 1, .018), shift=sh))); big = k.noise(6, 6, .65); hand = k.attr('hand'); worn = k.worn(.002); hollow = k.hollow(.008)
    c = k.mix(k.add(k.mul(k.step(.28, .72, g), .65), k.mul(ring, .35)), dark, light); c = k.mix(k.mul(pore, .55), c, scaled(dark, .45)); c = k.mix(k.math('MULTIPLY', k.step(.35, .70, big), grey, True), c, k.mix(g, (.10, .092, .080), (.29, .27, .235))); c = k.mix(.55, c, k.mix(1., c, k.mix(k.math('FRACT', k.mul(k.attr('plank'), 5.3)), (.62, .60, .58), (1.35, 1.28, 1.2)), 'MULTIPLY'))
    c = k.mix(k.mul(worn, .35), c, scaled(light, 1.25)); c = k.mix(k.mul(hand, .62), c, scaled(dark, .55)); c = k.mix(k.math('MULTIPLY', k.add(k.step(.12, .7, hollow), k.mul(k.step(.52, .75, big), .4)), dirt, True), c, (.020, .015, .010)); ro = k.sub(k.add(.60, k.mul(g, .22)), k.mul(hand, polish))
    b = k.bump(big, .003, .4); b = k.bump(k.sub(k.add(k.mul(g, .8), k.mul(ring, .3)), k.mul(pore, .7)), .0005, .9, b); return k.done(Base_Color=c, Roughness=ro, Normal=b)

def leather(name, base=(.075, .036, .017), worn=(.25, .14, .068), wear=.8, rough=.48, grain=1.):
    k = Nodes(name); big = k.noise(13, 6, .65); mid = k.noise(90, 5, .6); ed = k.worn(.0016); cell = k.step(0, .16, k.n('TexVoronoi', i={'Vector': k.where(), 'Scale': 780.}, feature='DISTANCE_TO_EDGE').outputs['Distance']); crease = k.mul(k.step(.022, 0., k.n('TexVoronoi', i={'Vector': k.where(), 'Scale': 130.}, feature='DISTANCE_TO_EDGE').outputs['Distance']), k.step(.50, .66, big), .4); we = k.mul(k.max(ed, k.mul(k.step(.56, .72, k.add(k.mul(mid, .45), k.mul(big, .6))), .65)), wear)
    c = k.mix(k.step(.3, .7, big), scaled(base, .55), scaled(base, 1.25)); c = k.mix(we, c, worn); c = k.mix(crease, c, scaled(base, .3)); c = k.mix(k.mul(k.step(.2, .8, k.hollow(.005)), .85), c, (.012, .008, .005)); b = k.bump(big, .004, .5); b = k.bump(k.add(k.mul(cell, .35 * grain), k.sub(k.mul(mid, .8), k.mul(crease, 1.3))), .00035, .9, b)
    return k.done(Base_Color=c, Roughness=k.add(rough, k.mul(k.sub(mid, .5), .4), k.mul(we, .12)), Normal=b, IOR=1.48)

def cord(name, colour=(.30, .235, .15), twist=900., dirt=.7):
    """hemp or linen line; the strands run slantwise along each turn"""
    k = Nodes(name); uv = k.n('SeparateXYZ', k.n('UVMap').outputs[0]); at = k.where(); fibre = k.noise(1100, 3, .7, at); w = k.n('TexWave', i={'Vector': k.where((1, 1, .55), (0, .5, .7)), 'Scale': twist / 6.28 * 1.6, 'Distortion': 1.2, 'Detail': 2}).outputs[1]; big = k.noise(22, 5)
    c = k.mix(k.add(k.mul(fibre, .5), k.mul(w, .5)), scaled(colour, .45), scaled(colour, 1.2)); c = k.mix(k.math('MULTIPLY', k.add(k.step(.05, .6, k.hollow(.003)), k.step(.5, .72, big)), dirt, True), c, scaled(colour, .13)); return k.done(Base_Color=c, Roughness=.88, Normal=k.bump(k.add(w, k.mul(fibre, .6)), .0005, .9))

def flat_picture(k, path, colour=True):
    im = bpy.data.images.load(path, check_existing=True); im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; x = k.n('TexImage', k.n('UVMap').outputs[0]); x.image = im; x.extension = 'EXTEND'; return x.outputs[0]
def picture(k, path, w, h, colour=True, mid=(0, 0)):
    im = bpy.data.images.load(path, check_existing=True); im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; p = k.n('SeparateXYZ', k.n('TexCoord').outputs['Object']); x = k.n('TexImage', k.n('CombineXYZ', k.add(k.math('DIVIDE', k.sub(p.outputs[0], mid[0]), w), .5), k.add(k.math('DIVIDE', k.sub(p.outputs[2], mid[1]), h), .5), 0.)); x.image = im; x.extension = 'EXTEND'; return x.outputs[0]

PRIMER = .8      # the pale ground a shield is baked with, so that any house's arms can be multiplied over it in the game
def painted(name, face, cuts, w, h, wear=.5, dark=(.075, .042, .021), light=(.27, .175, .095), mud=.6, mid_y=0.):
    """planks under a hand-painted face (or a pale ground without one): paint flakes along the grain, near the rim and round every cut"""
    k = Nodes(name); pl = k.attr('plank'); sh = k.n('CombineXYZ', k.mul(pl, 3.7), k.mul(pl, 1.9), k.mul(pl, 7.1)); g = k.noise(58, 9, .66, k.where((1, 1, .055), shift=sh), .5); big = k.noise(7, 7, .66); mid = k.noise(55, 6, .7); flake = k.noise(34, 6, .68, k.where((1, 1, .22), shift=sh)); fine = k.noise(500, 3, .6); cut = picture(k, cuts, w, h, False, (0, mid_y)); ed = k.worn(.003); hollow = k.hollow(.010); z = k.n('SeparateXYZ', k.n('TexCoord').outputs['Object']).outputs[2]
    timber = k.mix(k.step(.28, .72, g), dark, light); timber = k.mix(k.mul(k.step(.4, .7, big), .5), timber, k.mix(g, (.09, .08, .068), (.24, .22, .19))); fresh = k.mix(g, (.22, .13, .065), (.46, .32, .19))
    bare = k.add(k.mul(flake, .52), k.mul(big, .30), k.mul(g, .20), k.mul(k.attr('edge'), .10)); front = k.step(.4, .6, k.attr('face')); t = .635 - .16 * wear; bare = k.step(t, t + .016, bare); bare = k.max(bare, k.step(.10, .30, k.sub(cut, k.mul(fine, .08))), k.mul(ed, .9))
    coat = picture(k, face, w, h, True, (0, mid_y)) if face else (PRIMER,) * 3; fade = k.mix(k.step(.35, .7, big), (.72, .74, .76), (1.18, 1.14, 1.08)); coat = k.mix(1., coat, fade, 'MULTIPLY'); coat = k.mix(k.mul(k.step(.40, .30, g), .5), coat, scaled(dark, .6))
    timber = k.mix(front, k.mix(1., timber, (.58, .55, .52), 'MULTIPLY'), timber); bare = k.max(bare, k.inv(front)); cut = k.mul(cut, front); c = k.mix(bare, coat, timber); c = k.mix(k.step(.25, .7, cut), c, fresh); c = k.mix(k.step(.85, 1., cut), c, (.012, .008, .005)); splash = k.step(.10, -.45, k.add(z, k.mul(k.sub(mid, .5), .55), k.mul(k.sub(big, .5), .5))); dirt = k.math('MULTIPLY', k.add(k.step(.10, .7, hollow), k.mul(k.step(.50, .74, big), .45), k.mul(splash, .75)), mud, True); k.mul(k.inv(bare), k.inv(dirt)).node.label = 'paint'; c = k.mix(dirt, c, k.mix(mid, (.030, .021, .013), (.085, .060, .038)))
    b = k.bump(k.sub(k.mul(k.inv(bare), .5), k.mul(cut, 5.)), .0008, .9); b = k.bump(k.add(k.mul(g, .8), k.mul(fine, .1)), .0007, .8, b); return k.done(Base_Color=c, Roughness=k.add(.46, k.mul(mid, .16), k.mul(bare, .18), k.mul(dirt, .22)), Normal=b)

def banner(name, face, height, torn, w, h, threads=900., dirt=(.050, .036, .024), dirty=.5):
    """dyed wool with sewn-on emblems, faded by salt and sun, stained toward the hem and torn at the free edge. Light shows through"""
    k = Nodes(name); uv = k.n('SeparateXYZ', k.n('UVMap').outputs[0]); u, v = uv.outputs[0], uv.outputs[1]; U, V = k.mul(u, w * threads), k.mul(v, h * threads); wob = k.mul(k.noise(160, 3), 1.4); a = k.math('ABSOLUTE', k.math('SINE', k.mul(k.add(U, wob), math.pi))); b = k.math('ABSOLUTE', k.math('SINE', k.mul(k.sub(V, wob), math.pi))); weave = k.mul(k.add(a, b), .5); big = k.noise(4, 7, .66); mid = k.noise(40, 6, .65)
    c = k.mix(k.mul(k.inv(weave), .55), flat_picture(k, face), (.01, .01, .01)); c = k.mix(k.mul(k.step(.38, .72, big), .5), c, k.mix(1., c, (1.5, 1.42, 1.3), 'MULTIPLY')); low = k.step(.42, .0, k.add(v, k.mul(k.sub(mid, .5), .35))); c = k.mix(k.math('MULTIPLY', k.add(k.step(.50, .76, k.add(k.mul(big, .6), k.mul(mid, .42))), k.mul(low, .7)), dirty, True), c, dirt)
    n = k.bump(k.add(flat_picture(k, height, False), k.mul(mid, .5)), .0016, .7); n = k.bump(weave, .0005, .7, n); p = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': .88, 'Normal': n, 'Sheen Weight': .2, 'Specular IOR Level': .2}); t = k.n('BsdfTranslucent', i={'Color': k.mix(1., c, (1.3, 1.15, .9), 'MULTIPLY')}); s = k.n('MixShader', .30, p, t); k.put(k.out.inputs[0], k.n('MixShader', flat_picture(k, torn, False), k.n('BsdfTransparent'), s)); return k.m
def plain(name, colour, rough=.8, vary=.4, scale=60., sheen=0.):
    k = Nodes(name); g = k.noise(scale, 6, .65); return k.done(Base_Color=k.mix(k.step(.3, .7, g), scaled(colour, 1 - vary), scaled(colour, 1 + vary)), Roughness=k.add(rough, k.mul(k.sub(g, .5), .2)), Normal=k.bump(g, .0006, .5), Sheen_Weight=sheen)
def feather(name, colour):
    k = Nodes(name); uv = k.n('SeparateXYZ', k.n('UVMap').outputs[0]); barb = k.n('TexWave', i={'Vector': k.n('CombineXYZ', k.mul(uv.outputs[0], .25), uv.outputs[1], 0.), 'Scale': 22., 'Distortion': 1.5, 'Detail': 3}, bands_direction='Y').outputs[1]; return k.done(Base_Color=k.mix(k.add(k.mul(barb, .5), k.mul(k.noise(90), .6)), scaled(colour, .45), scaled(colour, 1.2)), Roughness=.75, Normal=k.bump(barb, .0006, .7), Sheen_Weight=.2)
def horn(name, dark=(.030, .022, .016), light=(.34, .255, .155)):
    """layered ox horn: pale at the bell, near black at the tip"""
    k = Nodes(name); v = k.n('SeparateXYZ', k.n('UVMap').outputs[0]).outputs[1]; g = k.noise(9, 7, .7, k.where((3, 3, 3)), 1.5); fine = k.noise(160, 5, .6); c = k.mix(k.step(.18, .82, k.add(k.mul(v, .8), k.mul(k.sub(g, .5), 1.1))), dark, light); c = k.mix(k.mul(k.step(.45, .75, fine), .35), c, scaled(dark, 1.4)); c = k.mix(k.mul(k.step(.1, .7, k.hollow(.006)), .8), c, (.012, .009, .006)); return k.done(Base_Color=c, Roughness=k.add(.27, k.mul(fine, .22)), Normal=k.bump(k.add(g, k.mul(fine, .25)), .0012, .5), IOR=1.54)
