"""Lit pictures of the dragon's head. python show_head.py HEAD.npz OUTDIR name,name [scale] [samples]"""
import sys; from look import *; import mats, vermithor_head as bh; from kit import nrm, A
def eyeball(c, r, look, mat, sd=1):
    u, w = np.linspace(0, np.pi * .75, 70), np.linspace(0, 2 * np.pi, 97)[:-1]; U, W = np.meshgrid(u, w, indexing='ij'); z = nrm(A(*look)); x = nrm(np.cross(A(0, 1, 0), z)); y = np.cross(z, x); a = U / .80; rr = r * (1 + .055 * np.exp(-(U / .5) ** 2)); p = c + (np.sin(U)[..., None] * (np.cos(W)[..., None] * x + np.sin(W)[..., None] * y) + np.cos(U)[..., None] * z) * rr[..., None]; n, m = U.shape
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij'); f = np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m], -1).reshape(-1, 4); return mesh('eye', p.reshape(-1, 3), f, mat, dict(a=a.ravel(), x=(a * np.cos(W)).ravel(), y=(a * np.sin(W)).ravel()))
def head(d, rust=True):
    mesh('skin', d['v'], d['f'], mats.hide(), dict(col=d['col'], wet=d['wet'], edge=d['edge'], metal=d['metal'])); at = lambda k: dict(s=d[k + '_s'], r=d[k + '_r'])
    mesh('teeth', d['teeth_v'], d['teeth_f'], mats.tooth(), at('teeth')); mesh('horn', d['horn_v'], d['horn_f'], mats.horn('horn'), at('horn')); mesh('plate', d['plate_v'], d['plate_f'], mats.horn('plate', (.030, .017, .013), (.085, .046, .030), (.25, .175, .11), .5, 2.), at('plate')); mesh('tongue', d['tv'], d['tf'], mats.flesh()); e = mats.eye()
    for s in (1, -1): eyeball(bh.EYE * [s, 1, 1], bh.ER, nrm(bh.LOOK + A(-.12, -.04, .15)) * [s, 1, 1], e)
CAMS = dict(three=((5.6, 1.0, 5.2), (.15, .10, .75), 62), side=((9.5, .5, .9), (0, .05, .55), 70), front=((-1.5, .1, 9.), (0, .10, .9), 88), eye=((3.1, 1.15, 2.9), (.62, .60, 1.25), 100), stump=((-5.2, 1.9, 5.0), (-.2, .30, .5), 60), mouth=((3.4, -.10, 4.4), (.2, -.2, 1.9), 75))
if __name__ == '__main__':
    d = np.load(sys.argv[1]); out, names = sys.argv[2], sys.argv[3].split(','); sc = float(sys.argv[4]) if len(sys.argv) > 4 else .7; sp = int(sys.argv[5]) if len(sys.argv) > 5 else 14
    reset(sp, 'sunset.exr', .35, 1.2, bg=(.035, .040, .046)); head(d); sun((4, 3.6, 2.6), 3.6, (1, .82, .62), .03); light((-5, 2.5, -3), (0, .3, 0), 3, 700, (.55, .7, 1.)); light((-3, 1, 7), (0, 0, 1), 4, 110, (.7, .8, 1.))
    for n in names: p, a, l = CAMS[n]; cam(p, a, l); shoot(f'{out}/h_{n}.jpg', int(1200 * sc), int(900 * sc))
    if len(names) > 1: sheet([f'{out}/h_{n}.jpg' for n in names], f'{out}/h.jpg')
