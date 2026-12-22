"""Pictures of the whole brute. python show_body.py HEAD.npz BODY.npz OUTDIR names [scale] [samples]"""
import sys; from look import *; import mats, show_head, brute_body as bb
CAMS = dict(three=((17, 7.5, 19), (0, 4.4, .5), 42), side=((40, 6, -1.5), (0, 4.4, -1.8), 58), top=((6, 34, 6), (3, 4, -3), 38), leg=((9, 2.6, 4), (1.2, 2.6, -2.2), 50), back=((-13, 9.5, -14), (0, 4.6, -1.5), 45), chest=((6.5, 4.6, 10.5), (.6, 4.9, 2.4), 55), below=((9, -7, 12), (3.5, 5, -1.5), 32), neck=((6.8, 6.8, 4.6), (.4, 5.5, 2.9), 50))
def body(d):
    at = lambda k: dict(s=d[k + '_s'], r=d[k + '_r']); mesh('hide', d['v'], d['f'], mats.hide('hide2'), dict(col=d['col'], wet=d['wet'], edge=d['edge']))
    mesh('bplate', d['plate_v'], d['plate_f'], mats.horn('bplate', (.030, .017, .013), (.085, .046, .030), (.25, .175, .11), .5, 1.2), at('plate')); mesh('claw', d['claw_v'], d['claw_f'], mats.horn('claw', (.045, .035, .028), (.03, .024, .02), (.10, .08, .06), .32, 2), at('claw')); mesh('digit', d['digit_v'], d['digit_f'], mats.horn('digit', (.05, .028, .021), (.055, .031, .024), (.035, .024, .02), .5, .7), at('digit'))
    m = mats.wing(); [mesh('wing%d' % s, d['mv'] * [s, 1, 1], d['mf'], m, dict(u=d['ms'], t=d['mt'], w=d['mw'], rim=d['mr'])) for s in (1, -1)]
if __name__ == '__main__':
    h, b = np.load(sys.argv[1]), np.load(sys.argv[2]); out, names = sys.argv[3], sys.argv[4].split(','); sc = float(sys.argv[5]) if len(sys.argv) > 5 else .6; sp = int(sys.argv[6]) if len(sys.argv) > 6 else 10
    reset(sp, 'sunset.exr', .55, 1.2, bg=(.12, .14, .16)); body(b); n0 = set(bpy.data.objects); show_head.head(h); [setattr(o, 'location', B(bb.H0)) for o in set(bpy.data.objects) - n0]
    sun((4, 4.6, 3), 3.6, (1, .84, .66), .03); light((-14, 8, -10), (0, 4, 0), 10, 6000, (.6, .75, 1.))
    for n in names: p, a, l = CAMS[n]; cam(p, a, l); shoot(f'{out}/b_{n}.jpg', int(1300 * sc), int(900 * sc))
    if len(names) > 1: sheet([f'{out}/b_{n}.jpg' for n in names], f'{out}/b.jpg')
