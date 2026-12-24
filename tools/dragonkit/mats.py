"""Dragon materials for Cycles. Colour comes painted on the vertices; these add grain, wear, wetness and light through skin."""
import bpy, numpy as np, math
class NT:
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear(); s.out = s.t.nodes.new('ShaderNodeOutputMaterial')
    def n(s, ty, *a, **k):
        x = s.t.nodes.new('ShaderNode' + ty); inp = k.pop('i', {})
        for q, v in k.items(): setattr(x, q, v)
        for i, v in enumerate(a): s.put(x.inputs[i], v)
        for q, v in inp.items(): s.put(x.inputs[q], v)
        return x
    def put(s, sock, v):
        if v is None: return
        if hasattr(v, 'outputs'): v = v.outputs[0]
        if hasattr(v, 'is_output'): s.t.links.new(v, sock)
        else: sock.default_value = (*v, 1) if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA' else v
    def math(s, op, a, b=None, c=None, clamp=False): return s.n('Math', a, b, c, operation=op, use_clamp=clamp).outputs[0]
    def mix(s, f, a, b, mode='MIX'): x = s.t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode; s.put(x.inputs[0], f); s.put(x.inputs[6], a); s.put(x.inputs[7], b); return x.outputs[2]
    def ramp(s, f, stops):
        x = s.t.nodes.new('ShaderNodeValToRGB'); s.put(x.inputs[0], f); e = x.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*c, 1) if isinstance(c, (tuple, list)) else (c, c, c, 1)
        return x.outputs[0]
    def noise(s, scale, detail=5, rough=.55, vec=None, dist=0): return s.n('TexNoise', i={'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': dist}).outputs[0]
    def step(s, a, b, x): return s.n('MapRange', i={'Value': x, 'From Min': a, 'From Max': b}, interpolation_type='SMOOTHSTEP').outputs[0]
    def attr(s, n): return s.n('Attribute', attribute_name=n)
    def bump(s, h, dist, strength=1, normal=None): return s.n('Bump', i={'Height': h, 'Distance': dist, 'Strength': strength, 'Normal': normal}).outputs[0]
    def pos(s): return s.n('TexCoord').outputs['Object']
    def ao(s, d): return s.math('SUBTRACT', 1., s.n('AmbientOcclusion', i={'Distance': d}, samples=4).outputs['AO'])
    def bsdf(s, **i): b = s.n('BsdfPrincipled', i={k.replace('_', ' '): v for k, v in i.items()}); s.put(s.out.inputs[0], b); return s.m

def hide(name='hide', rough=.50, net=30.):
    """net: how fine the small skin between scales is, cells per metre."""
    k = NT(name); P = k.pos(); col = k.attr('col').outputs['Color']; wet = k.attr('wet').outputs['Fac']; edge = k.attr('edge').outputs['Fac']; met = k.attr('metal').outputs['Fac']; cav = k.ao(.05); mid = k.noise(16, 6, .62, P); fine = k.noise(150, 5, .65, P); warp = k.n('VectorMath', P, k.n('VectorMath', k.n('TexNoise', i={'Vector': P, 'Scale': 9, 'Detail': 4}).outputs[1], (.10, .10, .10), operation='MULTIPLY').outputs[0]).outputs[0]
    def cells(sc, w): return k.step(w, 0., k.n('TexVoronoi', i={'Vector': warp, 'Scale': sc}, feature='DISTANCE_TO_EDGE').outputs['Distance'])
    n1, n2 = cells(net, .13), cells(net * 3.1, .12); pale = k.step(.50, .64, k.noise(1.3, 5, .6, P))
    c = k.mix(.6, col, k.ramp(mid, [(.28, .66), (.72, 1.32)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', n1, k.math('SUBTRACT', .62, k.math('MULTIPLY', pale, .62))), c, k.mix(1., c, (.30, .28, .28), 'MULTIPLY')); c = k.mix(k.math('MULTIPLY', k.math('MULTIPLY', n1, pale), k.math('SUBTRACT', .55, k.math('MULTIPLY', wet, .55))), c, (.095, .073, .050)); c = k.mix(k.math('MULTIPLY', n2, .30), c, k.mix(1., c, (.4, .38, .36), 'MULTIPLY')); c = k.mix(k.math('MULTIPLY', k.step(.56, .74, fine), .28), c, k.mix(1., c, (1.8, 1.7, 1.5), 'MULTIPLY'))
    dust = k.math('MULTIPLY', k.math('MULTIPLY', k.step(.35, .8, cav), k.step(.42, .62, k.noise(5, 5, .6, P))), k.math('SUBTRACT', .40, k.math('MULTIPLY', wet, .40))); c = k.mix(dust, c, (.10, .078, .058)); c = k.mix(k.math('MULTIPLY', k.step(.5, 1., cav), .65), c, (.008, .006, .005))
    ro = k.math('ADD', k.math('ADD', rough, k.math('MULTIPLY', k.math('SUBTRACT', mid, .5), .55)), k.math('MULTIPLY', k.math('SUBTRACT', 1., edge), .20)); ro = k.math('SUBTRACT', ro, k.math('ADD', k.math('MULTIPLY', wet, .38), k.math('MULTIPLY', met, .12))); ro = k.math('MAXIMUM', ro, .13)
    h = k.math('SUBTRACT', k.math('ADD', k.math('MULTIPLY', mid, 1.), k.math('MULTIPLY', fine, .30)), k.math('ADD', k.math('MULTIPLY', n1, .55), k.math('MULTIPLY', n2, .16))); nb = k.bump(h, .011, .75)
    return k.bsdf(Base_Color=c, Roughness=ro, Normal=nb, IOR=1.50, Metallic=k.math('MULTIPLY', met, .62), Subsurface_Weight=k.math('ADD', .04, k.math('MULTIPLY', wet, .5)), Subsurface_Radius=(1., .32, .18), Subsurface_Scale=.02, Coat_Weight=k.math('MULTIPLY', wet, .8), Coat_Roughness=.10)

def web(name='web', deep=(.040, .024, .015), warm=(.34, .135, .045)):
    """The skin slung between crest spines. h = (up, along, z)."""
    k = NT(name); s = k.n('SeparateXYZ', k.attr('h').outputs['Vector']); u, t = s.outputs[0], s.outputs[1]; P = k.pos(); m = k.noise(7, 6, .65, P); st = k.n('TexNoise', i={'Vector': k.n('CombineXYZ', k.math('MULTIPLY', t, 9.), k.math('MULTIPLY', u, 1.2), k.math('MULTIPLY', s.outputs[2], 3.)), 'Scale': 1.5, 'Detail': 5}).outputs[0]; e = k.math('MULTIPLY', k.step(.0, .22, t), k.step(1., .78, t)); w = k.math('MULTIPLY', k.math('MULTIPLY', k.step(.02, .35, u), k.step(1.02, .70, u)), e); w = k.math('MULTIPLY', w, k.step(.25, .60, k.math('ADD', k.math('MULTIPLY', m, .5), k.math('MULTIPLY', st, .5))))
    c = k.mix(w, deep, warm); c = k.mix(.6, c, k.ramp(st, [(.3, .4), (.7, 1.5)]), 'MULTIPLY'); nb = k.bump(k.math('ADD', st, m), .02, .7); b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': .5, 'Normal': nb}); k.put(k.out.inputs[0], k.n('MixShader', .28, b, k.n('BsdfTranslucent', i={'Color': c, 'Normal': nb}))); return k.m

def horn(name, root=(.030, .022, .018), mid=(.10, .066, .042), tip=(.34, .27, .18), rough=.45, scale=1.):
    k = NT(name); P = k.pos(); s = k.attr('s').outputs['Fac']; r = k.attr('r').outputs['Fac']; big = k.noise(5 * scale, 5, .6, P); fib = k.noise(38 * scale, 6, .7, P, 1.5); pit = k.noise(120 * scale, 4, .6, P); cav = k.ao(.04)
    t = k.math('ADD', s, k.math('ADD', k.math('MULTIPLY', k.math('SUBTRACT', big, .5), .55), k.math('MULTIPLY', k.math('SUBTRACT', r, .5), .16)), clamp=True); c = k.ramp(t, [(.05, root), (.62, mid), (1., tip)]); c = k.mix(.75, c, k.ramp(fib, [(.3, .45), (.7, 1.6)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', k.step(.25, .85, cav), .85), c, (.014, .010, .008))
    h = k.math('ADD', fib, k.math('MULTIPLY', pit, .4)); return k.bsdf(Base_Color=c, Roughness=k.math('ADD', rough, k.math('MULTIPLY', k.math('SUBTRACT', fib, .5), .5)), Normal=k.bump(h, .007 / scale, .7), IOR=1.54, Subsurface_Weight=.08, Subsurface_Scale=.01)

def tooth():
    k = NT('tooth'); P = k.pos(); s = k.attr('s').outputs['Fac']; r = k.attr('r').outputs['Fac']; n = k.noise(30, 5, .6, P); f = k.noise(150, 4, .6, P); t = k.math('ADD', s, k.math('MULTIPLY', k.math('SUBTRACT', n, .5), .45)); c = k.ramp(t, [(.22, (.10, .055, .026)), (.45, (.34, .235, .125)), (.75, (.60, .50, .34)), (1., (.66, .59, .46))]); c = k.mix(k.math('MULTIPLY', r, .35), c, (.32, .22, .11)); c = k.mix(k.step(.62, .74, f), c, k.mix(1., c, (.55, .45, .35), 'MULTIPLY'))
    return k.bsdf(Base_Color=c, Roughness=k.math('ADD', .20, k.math('MULTIPLY', n, .22)), Normal=k.bump(n, .004, .5), IOR=1.55, Subsurface_Weight=.35, Subsurface_Radius=(1., .7, .4), Subsurface_Scale=.015, Coat_Weight=.4, Coat_Roughness=.08)

def flesh():
    k = NT('tongue'); P = k.pos(); n = k.noise(9, 5, .6, P); f = k.n('TexVoronoi', i={'Vector': P, 'Scale': 70.}).outputs['Distance']; c = k.mix(k.step(.3, .7, n), (.13, .042, .045), (.30, .105, .095)); return k.bsdf(Base_Color=c, Roughness=k.math('ADD', .16, k.math('MULTIPLY', n, .25)), Normal=k.bump(k.math('ADD', f, n), .008, .6), Subsurface_Weight=.6, Subsurface_Radius=(1., .3, .2), Subsurface_Scale=.03, Coat_Weight=.7, Coat_Roughness=.08)

def eye(inner=(.95, .50, .06), outer=(.42, .075, .012), slit=.16):
    """Expects attributes a (0 at the middle of the pupil, 1 at the iris edge), x, y (across and up, same scale)."""
    k = NT('eye'); a, x, y = (k.attr(q).outputs['Fac'] for q in 'axy'); th = k.math('ARCTAN2', y, x); v = k.n('CombineXYZ', k.math('MULTIPLY', k.math('COSINE', th), 2.4), k.math('MULTIPLY', k.math('SINE', th), 2.4), k.math('MULTIPLY', a, .8)); fib = k.n('TexNoise', i={'Vector': v, 'Scale': 7, 'Detail': 7, 'Roughness': .7}).outputs[0]; blot = k.noise(16, 4, .6, k.pos())
    c = k.ramp(k.math('ADD', a, k.math('MULTIPLY', k.math('SUBTRACT', fib, .5), .5)), [(.12, inner), (.55, tuple((p + q) / 2 for p, q in zip(inner, outer))), (.85, outer), (1., (.05, .012, .006))]); c = k.mix(.75, c, k.ramp(fib, [(.32, .22), (.68, 1.9)]), 'MULTIPLY'); c = k.mix(.4, c, k.ramp(blot, [(.3, .5), (.7, 1.4)]), 'MULTIPLY')
    p = k.math('ADD', k.math('POWER', k.math('ABSOLUTE', k.math('DIVIDE', x, slit)), 1.5), k.math('POWER', k.math('ABSOLUTE', k.math('DIVIDE', y, .80)), 1.5)); c = k.mix(k.step(1.12, .92, p), c, (.0015, .001, .001)); c = k.mix(k.step(.98, 1.08, a), c, (.045, .016, .012))
    return k.bsdf(Base_Color=c, Roughness=.35, Coat_Weight=1., Coat_Roughness=.02, Coat_IOR=1.45, Emission_Color=c, Emission_Strength=.05)

def wing(skin=(.205, .138, .082), dark=(.045, .029, .018), glow=(.40, .235, .115)):
    """Leathery wing skin: creases, veins, wear and sunlight coming through. Attributes u (along), t (across), k (panel), w (metres from the nearest finger), rim."""
    k = NT('wing'); P = k.pos(); u, t, p, w, rim = (k.attr(q).outputs['Fac'] for q in ('u', 't', 'k', 'w', 'rim')); vec = lambda a, b: k.n('CombineXYZ', k.math('MULTIPLY', u, a), k.math('MULTIPLY', t, b), p)
    warp = lambda v, sc, am: k.n('VectorMath', v, k.n('VectorMath', k.n('TexNoise', i={'Vector': v, 'Scale': sc, 'Detail': 5}).outputs[1], (am, am, 0.), operation='MULTIPLY').outputs[0]).outputs[0]; cell = lambda v, sc, wd: k.step(wd, 0., k.n('TexVoronoi', i={'Vector': v, 'Scale': sc}, feature='DISTANCE_TO_EDGE').outputs['Distance'])
    v1 = warp(vec(2.0, 4.4), 1.2, .9); vein = k.math('MAXIMUM', cell(v1, 1., .022), k.math('MULTIPLY', cell(v1, 2.9, .035), .5)); cr = cell(warp(P, 3., .25), 9., .10); cr2 = cell(warp(P, 7., .12), 27., .13); wr = k.n('TexNoise', i={'Vector': warp(P, 1.4, .7), 'Scale': 7., 'Detail': 9, 'Roughness': .72, 'Distortion': 1.2}).outputs[0]; big, mid, fine = k.noise(.55, 7, .62, P), k.noise(4, 7, .68, P), k.noise(42, 5, .65, P); near = k.step(.75, .04, w); edge = k.step(.30, .0, rim)
    dk = k.math('ADD', k.math('MULTIPLY', k.step(.40, .60, big), .85), k.math('ADD', k.math('MULTIPLY', near, .85), k.math('MULTIPLY', edge, .55)), clamp=True); dk = k.math('MAXIMUM', dk, k.math('MULTIPLY', k.step(.28, .0, u), .85)); dk = k.math('MULTIPLY', dk, k.step(.15, .55, k.math('ADD', k.math('MULTIPLY', mid, .6), k.math('MULTIPLY', wr, .5)))); c = k.mix(dk, skin, dark); c = k.mix(.75, c, k.ramp(wr, [(.36, .28), (.64, 1.7)]), 'MULTIPLY'); c = k.mix(.6, c, k.ramp(mid, [(.30, .45), (.70, 1.55)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', vein, .5), c, (.050, .024, .015)); c = k.mix(k.math('MULTIPLY', cr, .35), c, k.mix(1., c, (.35, .30, .28), 'MULTIPLY')); c = k.mix(k.math('MULTIPLY', cr2, .40), c, k.mix(1., c, (.35, .32, .30), 'MULTIPLY')); c = k.mix(k.math('MULTIPLY', k.step(.60, .74, fine), .3), c, (.36, .27, .18))
    h = k.math('ADD', k.math('ADD', k.math('MULTIPLY', wr, 1.6), k.math('MULTIPLY', vein, .7)), k.math('SUBTRACT', k.math('ADD', k.math('MULTIPLY', mid, .8), k.math('MULTIPLY', fine, .25)), k.math('ADD', k.math('MULTIPLY', cr, .30), k.math('MULTIPLY', cr2, .20)))); nb = k.bump(h, .034, .75); b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': k.math('ADD', .40, k.math('MULTIPLY', mid, .30)), 'Normal': nb, 'IOR': 1.47})
    g = k.mix(.7, glow, k.ramp(wr, [(.3, .5), (.7, 1.4)]), 'MULTIPLY'); g = k.mix(dk, g, (.10, .045, .018)); g = k.mix(k.math('MULTIPLY', vein, .8), g, (.12, .028, .014)); g = k.mix(k.math('MULTIPLY', near, .8), g, (.02, .010, .006)); k.put(k.out.inputs[0], k.n('MixShader', .30, b, k.n('BsdfTranslucent', i={'Color': g, 'Normal': nb}))); return k.m

def rock(name='rock', a=(.115, .105, .092), b=(.045, .041, .037), moss=1.):
    k = NT(name); P = k.n('NewGeometry').outputs['Position']; up = k.n('SeparateXYZ', k.n('NewGeometry').outputs['Normal']).outputs[2]; big, mid, fine = k.noise(.7, 7, .65, P), k.noise(5, 8, .7, P), k.noise(60, 5, .7, P); lay = k.n('TexNoise', i={'Vector': k.n('Mapping', i={'Vector': P, 'Rotation': (.3, .2, 0), 'Scale': (.5, .5, 6.)}), 'Scale': 1.4, 'Detail': 7, 'Roughness': .65}).outputs[0]; crack = k.step(.03, 0., k.n('TexVoronoi', i={'Vector': k.n('VectorMath', P, k.n('VectorMath', k.n('TexNoise', i={'Vector': P, 'Scale': 1.5, 'Detail': 6}).outputs[1], (.9, .9, .9), operation='MULTIPLY').outputs[0]).outputs[0], 'Scale': 1.3}, feature='DISTANCE_TO_EDGE').outputs['Distance']); cav = k.ao(.35)
    c = k.mix(k.step(.35, .65, k.math('ADD', k.math('MULTIPLY', mid, .5), k.math('MULTIPLY', lay, .5))), b, a); c = k.mix(k.math('MULTIPLY', k.step(.52, .68, big), .5), c, (.13, .10, .072)); li = k.math('MULTIPLY', k.step(.60, .66, k.noise(9, 8, .75, P)), k.step(.0, .5, up)); c = k.mix(k.math('MULTIPLY', li, .6), c, (.23, .23, .185)); c = k.mix(k.math('MULTIPLY', crack, .8), c, (.012, .011, .010)); c = k.mix(k.math('MULTIPLY', k.step(.3, .9, cav), .7), c, (.016, .013, .010))
    m = k.math('MULTIPLY', k.math('MULTIPLY', k.step(.45, .85, up), k.step(.47, .60, k.math('ADD', k.math('MULTIPLY', big, .6), k.math('MULTIPLY', mid, .42)))), moss); c = k.mix(m, c, k.mix(fine, (.020, .030, .009), (.070, .080, .026))); h = k.math('ADD', k.math('ADD', mid, k.math('MULTIPLY', lay, .6)), k.math('SUBTRACT', k.math('MULTIPLY', fine, .16), k.math('MULTIPLY', crack, .4))); return k.bsdf(Base_Color=c, Roughness=k.math('ADD', .62, k.math('MULTIPLY', mid, .3)), Normal=k.bump(h, .10, .9), IOR=1.5)

def grass():
    k = NT('grass'); r = k.attr('r').outputs['Fac']; t = k.attr('t').outputs['Fac']; c = k.mix(r, (.055, .070, .018), (.200, .155, .060)); c = k.mix(t, k.mix(1., c, (.35, .35, .35), 'MULTIPLY'), c); b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': .55}); k.put(k.out.inputs[0], k.n('MixShader', .35, b, k.n('BsdfTranslucent', i={'Color': c}))); return k.m

def haze(m, far=900., col=(.30, .34, .40)):
    """Lay air between the eye and a far thing."""
    k = NT.__new__(NT); k.m = m; nt = m.node_tree; o = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); s = o.inputs[0].links[0].from_socket; N = lambda t: nt.nodes.new('ShaderNode' + t)
    d = N('CameraData').outputs['View Distance']; q = N('Math'); q.operation = 'DIVIDE'; nt.links.new(d, q.inputs[0]); q.inputs[1].default_value = -far; e = N('Math'); e.operation = 'EXPONENT'; nt.links.new(q.outputs[0], e.inputs[0]); x = N('MixShader'); em = N('Emission'); em.inputs[0].default_value = (*col, 1); nt.links.new(e.outputs[0], x.inputs[0]); nt.links.new(em.outputs[0], x.inputs[1]); nt.links.new(s, x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0]); return m

def leaves():
    k = NT('leaves'); r = k.attr('r').outputs['Fac']; i = k.n('ObjectInfo').outputs['Random']; c = k.mix(r, (.018, .030, .008), (.060, .070, .018)); c = k.mix(k.math('MULTIPLY', i, .6), c, (.105, .070, .020)); c = k.mix(k.step(-.2, -.6, r), c, (.050, .038, .028)); b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': .6}); k.put(k.out.inputs[0], k.n('MixShader', .3, b, k.n('BsdfTranslucent', i={'Color': c}))); return k.m

def earth():
    k = NT('earth'); P = k.pos(); a, b, c_ = k.noise(.09, 6, .6, P), k.noise(1.6, 7, .7, P), k.noise(34, 5, .7, P); c = k.mix(k.step(.35, .65, b), (.050, .036, .022), (.085, .066, .038)); c = k.mix(k.math('MULTIPLY', k.step(.42, .58, a), .85), c, k.mix(b, (.030, .040, .012), (.105, .100, .038))); far = k.step(60, 130, k.n('VectorMath', P, operation='LENGTH').outputs['Value']); W = k.n('VectorMath', P, k.n('VectorMath', k.n('TexNoise', i={'Vector': P, 'Scale': .01, 'Detail': 4}).outputs[1], (40., 40., 0.), operation='MULTIPLY').outputs[0]).outputs[0]; W = k.n('Mapping', i={'Vector': W, 'Scale': (.011, .016, 0.)}).outputs[0]; cell = k.n('SeparateXYZ', k.n('TexVoronoi', i={'Vector': W, 'Scale': 1.}).outputs['Color']).outputs[0]; fld = k.ramp(cell, [(.0, (.040, .056, .016)), (.3, (.135, .110, .042)), (.55, (.055, .070, .022)), (.75, (.075, .052, .030)), (1., (.170, .135, .055))]); fld = k.mix(.5, fld, k.ramp(c_, [(.25, .45), (.75, 1.4)]), 'MULTIPLY'); hedge = k.step(.05, .02, k.n('TexVoronoi', i={'Vector': W, 'Scale': 1.}, feature='DISTANCE_TO_EDGE').outputs['Distance']); fld = k.mix(hedge, fld, (.014, .022, .007)); c = k.mix(far, c, fld); return k.bsdf(Base_Color=c, Roughness=.9, Normal=k.bump(k.math('ADD', b, k.math('MULTIPLY', c_, .2)), .12, .9))
