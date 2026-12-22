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

def hide(name='hide', rough=.52):
    k = NT(name); P = k.pos(); col = k.attr('col').outputs['Color']; wet = k.attr('wet').outputs['Fac']; edge = k.attr('edge').outputs['Fac']; cav = k.ao(.05); mid = k.noise(22, 6, .62, P); fine = k.noise(140, 5, .65, P)
    crack = k.n('TexVoronoi', i={'Vector': k.n('VectorMath', P, k.n('VectorMath', k.n('TexNoise', i={'Vector': P, 'Scale': 30, 'Detail': 3}).outputs[1], (.03, .03, .03), operation='MULTIPLY').outputs[0]).outputs[0], 'Scale': 95.}, feature='DISTANCE_TO_EDGE').outputs['Distance']; crk = k.step(.09, 0., crack)
    c = k.mix(.55, col, k.ramp(mid, [(.28, .45), (.72, 1.5)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', k.step(.55, .72, fine), .30), c, k.mix(1., c, (1.7, 1.6, 1.5), 'MULTIPLY')); c = k.mix(k.math('MULTIPLY', crk, .35), c, k.mix(1., c, (.4, .38, .38), 'MULTIPLY'))
    dust = k.math('MULTIPLY', k.math('MULTIPLY', k.step(.35, .8, cav), k.step(.42, .62, k.noise(5, 5, .6, P))), k.math('SUBTRACT', .55, k.math('MULTIPLY', wet, .55))); c = k.mix(dust, c, (.115, .085, .062)); c = k.mix(k.math('MULTIPLY', k.step(.5, 1., cav), .6), c, (.012, .008, .007))
    ro = k.math('ADD', k.math('ADD', rough, k.math('MULTIPLY', k.math('SUBTRACT', mid, .5), .45)), k.math('MULTIPLY', k.math('SUBTRACT', 1., edge), .22)); ro = k.math('SUBTRACT', ro, k.math('MULTIPLY', wet, .40)); ro = k.math('MAXIMUM', ro, .12)
    h = k.math('SUBTRACT', k.math('ADD', k.math('MULTIPLY', mid, 1.), k.math('MULTIPLY', fine, .35)), k.math('MULTIPLY', crk, .16)); nb = k.bump(h, .010, .65)
    return k.bsdf(Base_Color=c, Roughness=ro, Normal=nb, IOR=1.48, Subsurface_Weight=k.math('ADD', .06, k.math('MULTIPLY', wet, .5)), Subsurface_Radius=(1., .32, .18), Subsurface_Scale=.02, Coat_Weight=k.math('MULTIPLY', wet, .8), Coat_Roughness=.10)

def horn(name, root=(.030, .022, .018), mid=(.10, .066, .042), tip=(.34, .27, .18), rough=.45, scale=1.):
    k = NT(name); P = k.pos(); s = k.attr('s').outputs['Fac']; r = k.attr('r').outputs['Fac']; big = k.noise(5 * scale, 5, .6, P); fib = k.noise(38 * scale, 6, .7, P, 1.5); pit = k.noise(120 * scale, 4, .6, P); cav = k.ao(.04)
    t = k.math('ADD', s, k.math('ADD', k.math('MULTIPLY', k.math('SUBTRACT', big, .5), .55), k.math('MULTIPLY', k.math('SUBTRACT', r, .5), .16)), clamp=True); c = k.ramp(t, [(.05, root), (.5, mid), (.97, tip)]); c = k.mix(.75, c, k.ramp(fib, [(.3, .45), (.7, 1.6)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', k.step(.25, .85, cav), .85), c, (.014, .010, .008))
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

def wing(top=(.105, .040, .026), dark=(.030, .017, .015), glow=(.40, .115, .045)):
    """Thin wing skin: veins, creases, scarring, and sunlight coming through. Attributes u, t, w (metres from the nearest finger), rim."""
    k = NT('wing'); P = k.pos(); w = k.attr('w').outputs['Fac']; rim = k.attr('rim').outputs['Fac']; fl = k.n('Mapping', i={'Vector': k.n('CombineXYZ', k.math('MULTIPLY', k.attr('u').outputs['Fac'], 2.6), k.math('MULTIPLY', k.attr('t').outputs['Fac'], 5.2), k.attr('k').outputs['Fac'])}).outputs[0]; warp = k.n('VectorMath', fl, k.n('VectorMath', k.n('TexNoise', i={'Vector': P, 'Scale': 1.1, 'Detail': 5}).outputs[1], (.9, .9, .0), operation='MULTIPLY').outputs[0]).outputs[0]
    def web(sc, wid): d = k.n('TexVoronoi', i={'Vector': warp, 'Scale': sc}, feature='DISTANCE_TO_EDGE').outputs['Distance']; return k.step(wid, 0., d)
    v = k.math('MAXIMUM', web(1.0, .030), k.math('MULTIPLY', web(2.7, .045), .55)); v2 = k.math('MULTIPLY', web(8., .07), .28); vein = k.math('MAXIMUM', v, v2); big = k.noise(.7, 6, .6, P); mid = k.noise(5, 6, .65, P); fine = k.noise(45, 5, .65, P); near = k.step(.45, .0, w); cr = k.n('TexVoronoi', i={'Vector': P, 'Scale': 38.}, feature='DISTANCE_TO_EDGE').outputs['Distance']; cr = k.step(.10, 0., cr)
    c = k.mix(k.step(.35, .68, big), top, dark); c = k.mix(k.math('MULTIPLY', near, .8), c, (.036, .021, .018)); c = k.mix(.6, c, k.ramp(mid, [(.3, .5), (.7, 1.6)]), 'MULTIPLY'); c = k.mix(k.math('MULTIPLY', vein, .55), c, (.030, .012, .011)); c = k.mix(k.math('MULTIPLY', cr, .35), c, (.02, .012, .011)); c = k.mix(k.math('MULTIPLY', k.step(.16, .0, rim), .7), c, (.028, .016, .014)); c = k.mix(k.math('MULTIPLY', k.step(.62, .75, fine), .3), c, (.20, .13, .10))
    h = k.math('ADD', k.math('MULTIPLY', vein, 1.), k.math('ADD', k.math('MULTIPLY', mid, 1.2), k.math('SUBTRACT', k.math('MULTIPLY', fine, .35), k.math('MULTIPLY', cr, .18)))); nb = k.bump(h, .03, .6); b = k.n('BsdfPrincipled', i={'Base Color': c, 'Roughness': k.math('ADD', .42, k.math('MULTIPLY', mid, .25)), 'Normal': nb, 'IOR': 1.45})
    g = k.mix(k.step(.3, .7, mid), glow, tuple(x * .45 for x in glow)); g = k.mix(k.math('MULTIPLY', vein, .85), g, (.10, .012, .008)); g = k.mix(k.math('MULTIPLY', near, .85), g, (.02, .006, .004)); tr = k.n('BsdfTranslucent', i={'Color': g, 'Normal': nb}); k.put(k.out.inputs[0], k.n('MixShader', .30, b, tr)); return k.m
