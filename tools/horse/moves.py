"""Every move the horse makes, worked out from how horses move: footfall order, time on the ground, joint limits.

Each clip is an array of skinning matrices at 60 rows a second. A stance hoof travels backwards at exactly the
clip's own speed, so nothing slides when the game plays a gait at `SPEED[name]`.
"""
import numpy as np
from rig import *

FPS = 60
TAU = 2 * np.pi
sm = lambda a, b, t: (lambda u: u * u * (3 - 2 * u))(np.clip((t - a) / (b - a), 0, 1))


class Gait:
    def __init__(s, speed, time, on, order, lift, knee, height=0., bob=(0, 0), pitch=(0, 0, 0), spine=(0, 0), neck=0., head=0., nod=(0, 0), reach=0., roll=0., sway=0., tail=0., sink=.4, wide=1.):
        s.__dict__.update({k: v for k, v in locals().items() if k != 's'})


# order: when each hoof lands, as a share of the stride. on: how long it stays down, hind then fore.
GAITS = {
    'Walk': Gait(1.55, 1.10, (.61, .60), dict(hl=0, fl=.24, hr=.5, fr=.74), (.10, .13), .95, height=-.012, bob=(.012, .0), pitch=(.012, 2, .1), spine=(.0, 0), neck=.16, head=-.10, nod=(.075, 2), roll=.035, sway=.05, tail=.10, sink=.30),
    'Trot': Gait(3.8, .70, (.38, .37), dict(hl=0, fr=.0, hr=.5, fl=.5), (.17, .22), 1.35, height=-.035, bob=(.032, .29), pitch=(.006, 2, 0), neck=-.02, head=.05, nod=(.02, 2), roll=.018, sway=.018, tail=.16, sink=.52),
    'Canter': Gait(6.4, .60, (.29, .27), dict(hl=0, hr=.27, fl=.31, fr=.56), (.20, .25), 1.45, height=-.04, bob=(.045, .57), pitch=(.085, 1, .78), spine=(.09, .05), neck=.05, head=.0, nod=(.10, 1), reach=.05, tail=.26, sink=.60),
    'Gallop': Gait(12.0, .455, (.19, .18), dict(hl=0, hr=.12, fl=.36, fr=.49), (.25, .31), 1.75, height=-.055, bob=(.04, .52), pitch=(.055, 1, .83), spine=(.19, .06), neck=.16, head=-.30, nod=(.10, 1), reach=.10, tail=.42, sink=.58, wide=.72),
}
DROP = dict(Walk=.04, Trot=.055, Canter=.055, Gallop=.04, Back=.06, TurnL=.06, TurnR=.06)      # how far the trunk sinks so that every hoof on the ground can reach it
GAITS['Back'] = Gait(-.75, 1.15, (.58, .58), dict(hl=0, fr=.06, hr=.5, fl=.56), (.09, .10), .75, bob=(.008, 0), pitch=(.006, 2, 0), neck=-.10, head=.22, nod=(.02, 2), roll=.02, sway=.03, tail=-.02, sink=.25)
for _n in ('TurnL', 'TurnR'): GAITS[_n] = Gait(.0001, 1.2, (.66, .66), dict(hl=0, fl=.25, hr=.5, fr=.75), (.09, .13), .95, bob=(.008, 0), pitch=(.004, 2, 0), neck=-.04, head=.12, nod=(.02, 2), roll=.02, tail=0, sink=.2)
SPIN = {'TurnL': 1.35, 'TurnR': -1.35}      # radians a second, to the horse's left and right
SPEED = {k: g.speed for k, g in GAITS.items()}


def trunk(p, at=(0, 0, 0), pitch=0., roll=0., yaw=0., flex=0., side=0., neck=(0, 0, 0), look=0., head=0., jaw=0., ears=(0, 0), tail=(0, 0, 0), swish=0., mane=(0, 0), pivot='chest'):
    """flex rounds the back. neck: base, middle and poll bend, positive is down. side bends the whole horse, positive to its left (+X)."""
    P = ID[pivot]; W = ry(yaw) @ rx(pitch) @ rz(roll)
    p.R[0] = W; p.P[0] = np.array(at, float) + REST[P] - W @ REST[P]
    p.put('pelvis', rx(-flex * .75) @ ry(-side * .35)); p.put('loin', rx(flex * .85) @ ry(side * .3)); p.put('chest', rx(flex * .35) @ ry(side * .3)); p.put('withers', rx(-flex * .1) @ ry(side * .15))
    a, b, c = neck; y = side * .35 + look
    p.put('neck1', rx(a) @ ry(y * .34)); p.put('neck2', rx(b) @ ry(y * .33)); p.put('neck3', rx(c) @ ry(y * .33)); p.put('head', rx(head) @ ry(look * .25))
    p.put('jaw', rx(jaw)); p.put('ear_l', rx(ears[0])); p.put('ear_r', rx(ears[1]))
    # hair hangs from gravity and trails behind the wind, whatever the horse does with its neck
    for n, k in (('tail1', .45), ('tail2', .35), ('tail3', .25), ('tail4', .2)): p.put(n, rx(tail[0] * k + tail[1] * k * k) @ rz(swish * k))
    for n, k in (('mane1', .8), ('mane2', 1.), ('mane3', 1.), ('forelock', .6)): p.put(n, rz(mane[1] * k) @ rx(mane[0] * k))


def hoof_cycle(g, leg, t):
    """Where one hoof is at time t of the stride: along, up, its pitch, the pastern's angle, knee fold, load, shoulder swing."""
    fast = g.speed > 5; front = leg[0] == 'f'; on = g.on[1 if front else 0]; u = (t - g.order[leg]) % 1.; run = g.speed * g.time * on; ahead = run * (.52 if front else .44) + g.reach * (1 if front else .8); lift = g.lift[1 if front else 0]
    if u < on:
        s = u / on; along = ahead - run * s; load = np.sin(np.pi * np.clip(s * (1. if fast else 1.12), 0, 1) ** (.8 if fast else 1.)) ** (1.2 if fast else .9)
        roll = sm(.45 if fast else .66, 1.04, s) * (g.speed > 1); pitch = (.62 if fast else 1.05) * roll ** 1.3 - .06 * (1 - sm(0, .12, s))
        return along, 0., pitch, -g.sink * load + pitch * .9, 0. + .10 * sm(.86, 1, s) * front, load, along
    s = (u - on) / (1 - on); swing = g.time * (1 - on); v = -g.speed * swing
    a, b = ahead - run, ahead; h = s * s * (3 - 2 * s)
    along = a + (b - a) * h + v * .62 * (s * (1 - s) ** 2 - s * s * (1 - s)) * (.75 if g.speed > 5 else 1.)
    along += v * .38 * (s * (1 - s) ** 6 - s ** 6 * (1 - s))
    up = lift * (np.sin(np.pi * s ** (.80 if front else .88)) ** 1.35)
    fold = np.sin(np.pi * s ** .80) ** 1.5
    pitch = ((.62 * sm(.45, 1.04, 1.) ** 1.3) if g.speed > 5 else 1.05 * sm(.66, 1.04, 1.) ** 1.3) * (g.speed > 1) * (1 - sm(0, .5, s)) + (1.15 if front else .95) * (lift / .2) ** .35 * fold - .12 * sm(.72, .97, s) + .06 * sm(.95, 1, s)
    return along, up, pitch, pitch * .92 + .22 * fold, .10 * (1 - sm(0, .2, s)) + g.knee * fold if front else 0., 0., along


def gait(name, curve=0.):
    g = GAITS[name]; spin = SPIN.get(name, 0.); n = round(g.time * FPS); out = []; worst = 0; drop = DROP.get(name, 0.)
    for k in range(n + 1):
        t = k / n; p = Pose(); w = lambda f, at=0.: np.cos(TAU * (f * t - at))
        A, F, at = g.pitch; amp, bob = g.bob
        beat = 2 if name in ('Walk', 'Trot') else 1
        lateral = np.sin(TAU * (t - .10)); nod = g.nod[0] * w(g.nod[1], bob + .10)
        flex = g.spine[0] * w(1, g.spine[1])
        neck = np.array([.55, .3, .15]) * g.neck + nod * np.array([.5, .3, .1])
        bounce = w(beat, bob * beat if beat == 1 else .5 if name == 'Trot' else .15)
        trunk(p, (0, g.height - drop + amp * bounce, 0), A * w(F, at), roll=g.roll * lateral - curve * .10 * (abs(g.speed) / 6) ** .5, flex=flex + .02, side=g.sway * np.sin(TAU * (t + .12)) + curve * .20,
              neck=neck, head=g.head - nod * .55, look=curve * .16 + .35 * np.sign(spin), ears=(.25 * (g.speed > 10), .25 * (g.speed > 10)),
              tail=(g.tail * 1.6 + .05 * w(beat, .3), g.tail * .6 * w(beat, .55)), swish=.12 * np.sin(TAU * t), mane=(g.tail * .5 + .12 * w(beat, .35), .10 * w(beat, .6)))
        for leg in LEGS:
            along, up, pitch, pas, knee, load, s = hoof_cycle(g, leg, t); front = leg[0] == 'f'
            base = SOLE[leg] * np.array([g.wide, 1, 1]); ang = curve * .05; twist = 0.
            if spin:      # planted hooves stay put while the horse turns over them
                on = g.on[front]; u = (t - g.order[leg]) % 1.; q = 1 - 2 * u / on if u < on else -1 + 2 * sm(0, 1, (u - on) / (1 - on)); twist = spin * g.time * on * .5 * q; base = ry(twist) @ (base - [0, 0, -.25]) + [0, 0, -.25]
            before, p.slack = p.slack, -1.
            p.leg(leg, base + np.array([along * np.sin(ang) + curve * .02, up, along * np.cos(ang)]), pitch, pas, knee, shoulder=-.20 * np.clip(s / .6, -1.2, 1.2) if front else 0., turn=twist)
            p.slack = max(before, p.slack if load > .02 or up == 0. else -1.)
        worst = max(worst, p.slack); out.append(p.matrices())
    return np.array(out), worst



# ---------------------------------------------------------------- single moves, posed by hand from footage
def curve(keys, t):
    k = np.array([a for a, _ in keys], float); v = np.array([np.atleast_1d(b) for _, b in keys], float); d = np.zeros_like(v)
    if len(k) > 2: d[1:-1] = (v[2:] - v[:-2]) / (k[2:] - k[:-2])[:, None]
    flat = (v[1:-1] - v[:-2]) * (v[2:] - v[1:-1]) <= 0 if len(k) > 2 else None
    if flat is not None: d[1:-1][flat] = 0
    t = np.clip(t, k[0], k[-1]); i = min(np.searchsorted(k, t, 'right') - 1, len(k) - 2); h = k[i + 1] - k[i]; u = (t - k[i]) / h
    out = v[i] * (1 + 2 * u) * (1 - u) ** 2 + d[i] * h * u * (1 - u) ** 2 + v[i + 1] * u * u * (3 - 2 * u) + d[i + 1] * h * u * u * (u - 1)
    return out if len(out) > 1 else out[0]


def play(seconds, body, legs, extra=None):
    """body: curves for trunk(). legs: for each leg a curve of (along, up, pitch, knee, side, with the body)."""
    n = round(seconds * FPS); out = []; worst = 0.
    for i in range(n + 1):
        t = i / FPS; p = Pose(); a = {k: curve(v, t) for k, v in body.items()}
        if extra: extra(a, t)
        trunk(p, **a)
        for leg in LEGS:
            z, up, pitch, knee, x, tied = curve(legs[leg], t); tied = np.clip(tied, 0, 1); front = leg[0] == 'f'
            W = ry(a.get('yaw', 0) * tied) @ rx(a.get('pitch', 0) * tied) @ rz(a.get('roll', 0) * tied); s = SOLE[leg] + [x, up, z]
            free = p.P[0] + p.R[0] @ s; at = s * (1 - tied) + free * tied
            before, p.slack = p.slack, -1.; p.leg(leg, at, pitch, pitch * .9 - (.16 if tied < .5 and up < .01 else 0), knee, turn=W, shoulder=-.25 * np.clip(z, -.8, .8) if front else 0.); p.slack = max(before, p.slack if up < .01 and tied < .1 else -1.)
        worst = max(worst, p.slack); out.append(p.matrices())
    return np.array(out), worst


O = (0, 0, 0, 0, 0, 0)
same = lambda *k: [(0, O), *k]


def idle():
    T = 6.; w = lambda f, p=0.: np.sin(TAU * (f * t_[0] / T + p)); t_ = [0.]
    def live(a, t):
        t_[0] = t; flick = lambda at, k=.22: np.exp(-(((t - at + T / 2) % T - T / 2) / k) ** 2)
        a.update(at=(.012 * w(1), -.012 + .004 * w(2), 0), roll=.012 * w(1), flex=.02 + .012 * w(2, .1), side=.03 * w(1, .2), neck=np.array([.02, .02, 0]) + .025 * w(1, .4), look=.10 * w(1, .3) + .22 * (flick(3.3, .5) - .0), head=.02 * w(2, .3),
                 ears=(.05 + .55 * flick(1.1, .10) + .2 * flick(3.3, .4), .05 + .5 * flick(2.4, .1) + .45 * flick(4.7, .1)), tail=(.02, .02 * w(2)), swish=.10 * w(1) + .5 * (flick(4.0) - flick(4.45)), mane=(.02 * w(2), .03 * w(1)), jaw=.03 * flick(5.1, .3))
    # one hind leg rests on its toe
    rest = {l: [(0, O), (T, O)] for l in LEGS}; rest['hr'] = [(0, (.10, .035, .55, 0, 0, 0)), (T, (.10, .035, .55, 0, 0, 0))]
    return play(T, {'at': [(0, (0, 0, 0)), (T, (0, 0, 0))]}, rest, live)


def single(name):
    if name == 'Rear':
        up = -.98; fold = lambda z, y, k: (z, y, .9, k, 0, 1)
        return play(2.5, dict(at=[(0, (0, 0, 0)), (.30, (0, -.09, -.05)), (.85, (0, .43, -.62)), (1.25, (0, .47, -.66)), (1.55, (0, .40, -.60)), (2.0, (0, -.07, -.04)), (2.5, (0, 0, 0))], pitch=[(0, 0), (.30, .05), (.85, up), (1.25, up - .06), (1.55, up + .1), (2.0, .05), (2.5, 0)],
            flex=[(0, .02), (.35, .20), (.85, .02), (1.6, .06), (2.05, .14), (2.5, .02)], neck=[(0, (0, 0, 0)), (.30, (.12, .06, 0)), (.85, (.22, .16, .16)), (1.25, (.12, .10, .14)), (1.55, (.24, .16, .16)), (2.05, (.10, .06, .02)), (2.5, (0, 0, 0))], head=[(0, 0), (.85, .42), (1.25, .28), (1.6, .42), (2.5, 0)],
            jaw=[(0, 0), (.7, .22), (1.2, .30), (1.7, .1), (2.5, 0)], ears=[(0, (0, 0)), (.4, (.7, .7)), (1.7, (.7, .7)), (2.5, (0, 0))], tail=[(0, (0, 0)), (.8, (.65, .1)), (1.5, (.75, .1)), (2.1, (.1, 0)), (2.5, (0, 0))], swish=[(0, 0), (.9, .25), (1.4, -.25), (2.5, 0)], mane=[(0, (0, 0)), (.8, (.5, .1)), (1.9, (-.35, .2)), (2.5, (0, 0))]),
            dict(hl=same((.28, (.22, 0, 0, 0, .03, 0)), (2.05, (.22, 0, 0, 0, .03, 0)), (2.5, O)), hr=same((.34, (.10, 0, 0, 0, -.03, 0)), (2.0, (.10, 0, 0, 0, -.03, 0)), (2.5, O)),
                 fl=same((.32, O), (.62, fold(.10, .34, 1.35)), (.95, fold(.36, .46, 1.05)), (1.22, fold(.10, .30, 1.5)), (1.5, fold(.34, .34, .8)), (1.95, (.05, 0, 0, 0, 0, 0)), (2.5, O)), fr=same((.30, O), (.58, fold(.14, .40, 1.5)), (.92, fold(.06, .30, 1.55)), (1.22, fold(.38, .46, .95)), (1.5, fold(.18, .28, 1.2)), (2.02, (.0, 0, 0, 0, 0, 0)), (2.5, O))))
    if name == 'Jump':
        tuck = lambda z, y, k, p=1.2: (z, y, p, k, 0, 1)
        return play(1.0, dict(at=[(0, (0, -.06, 0)), (.14, (0, -.02, 0)), (.32, (0, .52, 0)), (.50, (0, .78, 0)), (.68, (0, .50, 0)), (.86, (0, -.09, 0)), (1.0, (0, -.04, 0))], pitch=[(0, 0), (.16, -.20), (.32, -.40), (.50, -.04), (.68, .36), (.84, .14), (1.0, 0)], flex=[(0, .16), (.24, -.05), (.5, .20), (.72, .02), (.86, .22), (1, .1)],
            neck=[(0, (0, 0, 0)), (.25, (.05, 0, 0)), (.50, (.36, .22, .06)), (.72, (.05, 0, 0)), (.88, (.2, .1, 0)), (1, (.05, .02, 0))], head=[(0, -.05), (.5, -.22), (.75, .1), (1, -.05)], ears=[(0, (0, 0)), (1, (0, 0))], tail=[(0, (.5, .2)), (.4, (.35, .1)), (.7, (.9, .2)), (1, (.5, .2))], mane=[(0, (.3, 0)), (.3, (-.1, .1)), (.7, (.7, .1)), (1, (.3, 0))]),
            dict(hl=[(0, (.30, 0, 0, 0, 0, 0)), (.18, (-.35, 0, .4, 0, 0, 0)), (.34, (-.50, .06, .9, 0, 0, 1)), (.55, tuck(-.10, .40, 0)), (.76, tuck(.15, .30, 0, .6)), (.90, (.35, 0, 0, 0, 0, 0)), (1, (.1, 0, 0, 0, 0, 0))], hr=[(0, (.24, 0, 0, 0, 0, 0)), (.18, (-.40, 0, .4, 0, 0, 0)), (.34, (-.54, .06, .9, 0, 0, 1)), (.55, tuck(-.14, .42, 0)), (.78, tuck(.10, .30, 0, .6)), (.94, (.30, 0, 0, 0, 0, 0)), (1, (.15, 0, 0, 0, 0, 0))],
                 fl=[(0, (-.3, 0, .3, 0, 0, 0)), (.14, tuck(.10, .30, 1.2)), (.34, tuck(.32, .48, 1.75)), (.55, tuck(.30, .34, 1.1, .8)), (.74, (.34, .12, 0, 0, 0, .3)), (.80, (.26, 0, 0, 0, 0, 0)), (.90, (-.45, 0, .5, 0, 0, 0)), (1, (-.2, .25, 1., 1.2, 0, 0))], fr=[(0, (-.1, .1, .6, .6, 0, 0)), (.14, tuck(.16, .38, 1.4)), (.34, tuck(.34, .50, 1.75)), (.55, tuck(.36, .36, 1.0, .8)), (.78, (.44, .10, 0, 0, 0, .3)), (.86, (.36, 0, 0, 0, 0, 0)), (1, (-.40, 0, .4, 0, 0, 0))]))
    if name == 'Stop':      # hind hooves tuck under and slide with the horse, the fore hooves prop
        return play(1.1, dict(at=[(0, (0, -.05, 0)), (.25, (0, -.20, -.05)), (.60, (0, -.22, -.08)), (.85, (0, -.08, -.02)), (1.1, (0, 0, 0))], pitch=[(0, 0), (.25, -.20), (.6, -.24), (.85, -.04), (1.1, 0)], flex=[(0, .02), (.25, .34), (.6, .36), (1.1, .02)], neck=[(0, (.1, 0, 0)), (.25, (-.10, -.05, .08)), (.6, (.0, .05, .12)), (.85, (.12, .06, 0)), (1.1, (0, 0, 0))], head=[(0, -.2), (.3, .30), (.6, .34), (1.1, 0)], jaw=[(0, 0), (.3, .2), (1.1, 0)],
            ears=[(0, (.2, .2)), (.3, (.6, .6)), (1.1, (0, 0))], tail=[(0, (.6, .2)), (.4, (.1, 0)), (1.1, (0, 0))], mane=[(0, (.4, 0)), (.3, (-.45, .1)), (.7, (-.1, .1)), (1.1, (0, 0))]),
            dict(hl=[(0, (-.2, .15, .8, 0, 0, 0)), (.2, (.52, 0, -.10, 0, 0, 0)), (.62, (.58, 0, -.10, 0, 0, 0)), (.85, (.2, .04, .3, 0, 0, 0)), (1.1, O)], hr=[(0, (.1, .15, .5, 0, 0, 0)), (.18, (.46, 0, -.10, 0, 0, 0)), (.62, (.52, 0, -.10, 0, 0, 0)), (.78, (.45, 0, 0, 0, 0, 0)), (.95, (.15, .05, .3, 0, 0, 0)), (1.1, O)],
                 fl=[(0, (.3, 0, 0, 0, 0, 0)), (.14, (-.1, 0, .2, 0, 0, 0)), (.30, (.30, .10, .1, .5, 0, 0)), (.40, (.36, 0, 0, 0, 0, 0)), (.55, (.0, 0, .1, 0, 0, 0)), (.70, (.25, .08, .2, .5, 0, 0)), (.82, (.2, 0, 0, 0, 0, 0)), (1.1, O)], fr=[(0, (.0, .15, .8, 1, 0, 0)), (.14, (.36, .05, .1, .3, 0, 0)), (.22, (.36, 0, 0, 0, 0, 0)), (.40, (-.05, 0, .1, 0, 0, 0)), (.52, (.25, .1, .2, .6, 0, 0)), (.64, (.32, 0, 0, 0, 0, 0)), (.85, (.1, 0, 0, 0, 0, 0)), (1.1, O)]))
    if name == 'Hit':
        return play(.7, dict(at=[(0, (0, 0, 0)), (.12, (-.05, -.10, -.06)), (.35, (-.02, -.04, 0)), (.7, (0, 0, 0))], roll=[(0, 0), (.12, .09), (.4, -.02), (.7, 0)], side=[(0, 0), (.12, -.22), (.4, .05), (.7, 0)], flex=[(0, .02), (.12, .16), (.7, .02)], neck=[(0, (0, 0, 0)), (.14, (-.22, -.12, .05)), (.4, (.08, .04, 0)), (.7, (0, 0, 0))], head=[(0, 0), (.14, -.35), (.4, .1), (.7, 0)], jaw=[(0, 0), (.14, .3), (.7, 0)], look=[(0, 0), (.14, -.35), (.7, 0)],
            ears=[(0, (0, 0)), (.1, (.8, .8)), (.5, (.6, .6)), (.7, (0, 0))], tail=[(0, (0, 0)), (.2, (-.15, 0)), (.7, (0, 0))], swish=[(0, 0), (.2, .4), (.5, -.2), (.7, 0)]),
            dict(hl=same((.7, O)), hr=same((.10, O), (.24, (0, .07, .3, 0, -.08, 0)), (.36, (0, 0, 0, 0, -.13, 0)), (.55, (0, .04, .2, 0, -.05, 0)), (.7, O)), fl=same((.7, O)), fr=same((.08, O), (.2, (.03, .10, .5, .8, -.10, 0)), (.34, (.05, 0, 0, 0, -.16, 0)), (.55, (.02, .05, .3, .4, -.06, 0)), (.7, O))))
    side = -np.pi / 2 + .06; low = .37 - REST[ID['chest'], 1]; lie = lambda z, y, k, x=0., p=.5: (z, y, p, k, x, 1)
    if name == 'Death':      # shot where it stands: the knees go, then it rolls onto its left side
        return play(2.2, dict(at=[(0, (0, 0, 0)), (.25, (0, -.10, .02)), (.62, (.10, -.52, .12)), (.98, (.34, low + .16, .14)), (1.18, (.40, low, .14)), (1.32, (.41, low + .025, .14)), (1.5, (.41, low, .14)), (2.2, (.41, low, .14))], pitch=[(0, 0), (.25, .07), (.62, .24), (.98, .10), (1.2, 0), (2.2, 0)], roll=[(0, 0), (.25, -.05), (.62, -.30), (.98, -1.15), (1.2, side), (1.34, side + .05), (1.5, side), (2.2, side)], flex=[(0, .02), (.6, .25), (1.2, .02), (2.2, .06)], side=[(0, 0), (.6, .15), (1.2, -.12), (1.5, .03), (2.2, 0)],
            neck=[(0, (0, 0, 0)), (.2, (-.20, -.1, 0)), (.62, (.20, .1, 0)), (1.0, (-.05, -.05, 0)), (1.3, (.1, .05, 0)), (2.2, (.12, .06, 0))], look=[(0, 0), (.25, .2), (.8, -.55), (1.1, -.25), (1.32, .46), (1.44, .36), (1.6, .43), (2.2, .43)], head=[(0, 0), (.2, -.3), (.7, .15), (1.3, -.1), (2.2, -.12)], jaw=[(0, 0), (.25, .3), (1.3, .1), (2.2, .13)], ears=[(0, (0, 0)), (.2, (.7, .7)), (2.2, (.45, .45))], tail=[(0, (0, 0)), (.7, (.4, 0)), (1.3, (.2, 0)), (2.2, (.15, 0))], swish=[(0, 0), (1.0, .5), (1.35, -.25), (2.2, -.2)], mane=[(0, (0, 0)), (.9, (0, -.7)), (1.35, (.1, .5)), (2.2, (0, .35))]),
            dict(hl=same((.35, (.05, 0, 0, 0, 0, 0)), (.75, (.35, .16, .4, 0, -.05, .5)), (.92, lie(.30, .26, 0, -.18)), (1.15, lie(.28, .22, 0, -.12)), (1.4, lie(.12, .10, 0, -.03)), (2.2, lie(.10, .08, 0, .0))), hr=same((.40, (0, 0, .1, 0, 0, 0)), (.75, (.15, .12, .6, 0, 0, .5)), (1.15, lie(.02, .28, 0, .28)), (1.4, lie(-.08, .12, 0, .18)), (2.2, lie(-.08, .10, 0, .16))),
                 fl=same((.2, (-.02, 0, .1, .2, 0, 0)), (.58, (-.32, .12, 1.35, 1.9, 0, .2)), (.72, (-.22, .46, 1.7, 1.9, -.10, .8)), (.84, lie(-.06, .52, 1.8, -.22)), (1.0, lie(.05, .38, 1.5, -.22)), (1.35, lie(.22, .16, .8, -.07)), (2.2, lie(.20, .14, .75, .0))), fr=same((.24, (.03, 0, .1, .1, 0, 0)), (.62, (-.25, .08, 1.3, 1.8, 0, .3)), (1.0, lie(.25, .50, 1.4, .1)), (1.4, lie(.10, .24, 1.1, .16)), (2.2, lie(.08, .20, 1.05, .15)))))
    if name == 'Fall':      # brought down at the gallop: the forehand folds, it pitches over its shoulder and slides
        return play(2.3, dict(at=[(0, (0, -.06, 0)), (.18, (0, -.34, .05)), (.40, (.10, -.50, .10)), (.66, (.34, low + .30, .10)), (.90, (.42, low - .01, .06)), (1.05, (.42, low + .05, .04)), (1.25, (.42, low, .02)), (2.3, (.42, low, .02))], pitch=[(0, .04), (.18, .34), (.40, .60), (.66, .42), (.92, .02), (2.3, 0)], roll=[(0, 0), (.18, -.10), (.40, -.55), (.66, -1.25), (.90, side - .08), (1.1, side + .04), (1.3, side), (2.3, side)], yaw=[(0, 0), (.4, .15), (.9, .5), (1.4, .62), (2.3, .64)], flex=[(0, .1), (.3, -.12), (.8, .15), (2.3, .06)], side=[(0, 0), (.4, .22), (.9, -.15), (1.3, .05), (2.3, 0)],
            neck=[(0, (.15, .1, 0)), (.18, (-.25, -.12, 0)), (.42, (-.35, -.20, -.10)), (.8, (-.1, 0, 0)), (1.1, (.12, .06, 0)), (2.3, (.10, .05, 0))], look=[(0, 0), (.3, -.3), (.66, -.6), (.95, .3), (1.1, .44), (1.25, .35), (1.45, .42), (2.3, .42)], head=[(0, -.2), (.25, -.45), (.7, .2), (1.2, -.1), (2.3, -.12)], jaw=[(0, .05), (.25, .35), (1.2, .12), (2.3, .13)], ears=[(0, (.2, .2)), (.2, (.8, .8)), (2.3, (.45, .45))], tail=[(0, (.9, .3)), (.4, (1.2, .2)), (.9, (.5, 0)), (2.3, (.2, 0))], swish=[(0, 0), (.6, .5), (1.1, -.25), (2.3, -.2)], mane=[(0, (.6, 0)), (.4, (.9, -.3)), (1.0, (-.4, .5)), (2.3, (0, .35))]),
            dict(hl=[(0, (-.45, .10, 1, 0, 0, 0)), (.3, (-.50, .15, 1, 0, 0, .8)), (.66, lie(-.15, .30, 0, 0, 1)), (.95, lie(.35, .20, 0)), (1.3, lie(.12, .10, 0)), (2.3, lie(.10, .08, 0))], hr=[(0, (-.2, .2, 1.2, 0, 0, 0)), (.3, (-.45, .25, 1.2, 0, 0, .8)), (.66, lie(-.35, .30, 0, .1, 1)), (1.0, lie(.15, .35, 0, .3)), (1.4, lie(-.06, .12, 0, .18)), (2.3, lie(-.08, .10, 0, .16))],
                 fl=[(0, (.3, 0, 0, 0, 0, 0)), (.18, (-.25, .02, 1.2, 1.5, 0, .1)), (.42, (-.25, .36, 1.5, 2.0, -.10, .9)), (.8, lie(.0, .40, 1.7, -.15)), (1.2, lie(.28, .18, .8)), (2.3, lie(.20, .14, .75))], fr=[(0, (.0, .1, .8, 1, 0, 0)), (.18, (.05, .10, 1.2, 1.7, 0, .3)), (.42, (-.1, .30, 1.4, 1.9, 0, .9)), (.8, lie(.35, .45, 1.0, .1)), (1.25, lie(.10, .24, 1.1, .16)), (2.3, lie(.08, .20, 1.05, .15))]))
    raise KeyError(name)


SINGLES = ('Rear', 'Jump', 'Stop', 'Hit', 'Death', 'Fall')
LOOPS = ('Idle', 'Walk', 'Trot', 'Canter', 'Gallop', 'Back', 'TurnL', 'TurnR')


def clip(name): return idle() if name == 'Idle' else gait(name) if name in GAITS else single(name)
