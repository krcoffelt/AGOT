"""Dress, pose and photograph a playable character.
python hero.py OUT who view,view [parts|all] [head] [ground] [rest]      env RES SPP LV HAIR LOOK F"""
from gear import *
import stand                                                                                # sets the shared rest pose: import before measuring anyone
import heads, time
from looks import LOOK


class Marr(Gear):
    """Ysolde Marr, Lampwright Captain: fluted harness over mail, a long teal coat, and her lamp at her hip."""
    who = 'marr'; pal = dict(pad=(.020, .066, .070)); parts = 'padded_sleeves,hauberk,mantle,skirt,breastplate,fauld,belt,gorget,pauldrons,vambraces,gloves,greaves,tall_boots,cloak,lamp,scabbard'; right, left = 'marr_sword', 'marr_shield'

    stance = dict(pel=(-.035, -.022, 0), hip=(11, 1, 4), sp=(-7, 1, -5), hr=(-.40, .84, .20), sd=(.16, -.60, .78), hl=(.42, .95, .12), sn=(.62, .06, .78), fl=(.16, 0, .13), fr=(-.12, 0, -.05), yl=(28, 0), yr=(-6, 0), look=(-1.1, 1.56, 3.), lw=(.85,))

    def __init__(s):
        super().__init__(LOOK['marr']['recipe']); s.plate = M.metal('plate', (.50, .50, .49), .24, .04, .55, .8, .40, hammer=.10); s.linen = M.cloth('linen', (.026, .085, .088), 1200, (1.5, 1.45, 1.35), dirty=.6); s.coat = M.cloth('coat', (.016, .058, .064), 760, (1.4, 1.35, 1.25), dirty=.55, twill=True, hem=.40, rough=.95, sheen=.35); s.fz = M.thread('fz', (.04, .10, .10)); s.bootl = M.leather('bootl', (.040, .022, .013), (.15, .085, .045), .85, .46); s.wool = M.cloth('wool', (.020, .066, .072), 620, (1.35, 1.3, 1.2), dirt=(.085, .062, .042), dirty=.45, twill=True, hem=.18, rough=.95, sheen=.35); s.sole = M.leather('sole', (.030, .018, .011), (.10, .06, .035), .9, .62)

    def tall_boots(s): super().tall_boots(top=.44, slim=.80, turn=False)      # close-fitting, so the shin plates sit over them
    def skirt(s): s.coat_skirt(s.coat)
    def cloak(s):
        P = s.draped_cloak(s.wool)
        E = [P[0, 0 if P[0, 0, 0] * S > 0 else -1] + A(-.010 * S, -.012, .018) for S in (1, -1)]; [s.brooch(e, A(.25 * S, .40, 1.), .025) for e, S in zip(E, (1, -1))]; s.chain(E[0] + A(-.022, -.004, .006), E[1] + A(.022, -.004, .006), .045, s.brass); s.chain(E[0] + A(-.020, -.012, .006), E[1] + A(.020, -.012, .006), .078, s.brass)


CAST = dict(marr=Marr)
V = dict(hero=((-1.05, -2.30, 1.38), (.03, 0, 1.22), 62), front=((.30, -3.0, 1.40), (0, 0, 1.20), 62), bust=((-.28, -1.45, 1.60), (.01, 0, 1.50), 80), full=((-1.25, -4.4, 1.15), (0, 0, .91), 62), side=((2.4, -1.4, 1.5), (0, 0, 1.25), 70), back=((-.9, 3.2, 1.5), (0, 0, 1.10), 60), face=((.16, -.78, 1.655), (.004, -.03, 1.632), 90), three=((-.52, -.62, 1.66), (0, -.02, 1.625), 85), profile=((.80, -.16, 1.65), (0, 0, 1.620), 80), chest=((-.30, -.80, 1.36), (0, -.15, 1.28), 75), shoulder=((.85, -.80, 1.56), (.17, -.03, 1.43), 80), lamp=((-.62, -.95, .98), (-.13, -.18, .93), 80), hand=((-.9, -.95, 1.05), (-.42, -.18, 1.0), 75), feet=((.75, -1.5, .42), (0, -.03, .22), 62), foot=((.62, -.62, .30), (.12, -.05, .13), 70))

if __name__ == '__main__':
    a = sys.argv[1:]; reset(); k = CAST[a[1]](); parts = k.parts if len(a) < 4 or a[3] == 'all' else a[3]
    for p in parts.split(','):
        if p: t = time.time(); getattr(k, p)(); print(p, round(time.time() - t, 1), flush=True)
    k.flush()
    if 'head' in a: heads.__dict__[a[1]](int(os.environ.get('LV', 2)), float(os.environ.get('HAIR', .5)), collar=1.475, chest=k.braid_path())
    turn = lambda p: np.array(p, float)
    if 'rest' not in a:
        R, P = stand.solve(**k.stance); stand.apply(R, P); j = stand.IX['head']; turn = lambda p: R[j] @ (np.array(p, float) - stand.POS[j]) + P[j]
        if 'bare' not in a: stand.hold(R, P, k.right, k.left)
    if 'ground' in a: k.ground()
    h, st, rt, L = LIGHT[os.environ.get('LOOK', 'day')]; world(h, st, rt); [area(*q) for q in L]; strand() if 'ground' in a else 0; W, H = [int(x) for x in os.environ.get('RES', '480x600').split('x')]
    for v in a[2].split(','): c = V[v]; at = turn if v in ('face', 'three', 'profile') else (lambda p: p); camera(B(at(G(np.array(c[0], float)))), B(at(G(np.array(c[1], float)))), c[2], float(os.environ['F']) if 'F' in os.environ else None); shoot(f'{a[0]}_{v}.jpg', W, H, int(os.environ.get('SPP', 14)))
