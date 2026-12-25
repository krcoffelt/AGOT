"""The arms of the houses at First Tumbleton, drawn by us from written descriptions, not from anybody's pictures.

Each house paints any Sheet it is given: a round shield, a tall one, or a banner. ORDER is the number the game uses to pick a house.
    python houses.py <out.jpg>      a page with every house on both shield shapes
    python houses.py --game         Art/Textures/T_HouseArms.jpg, which the game's banners and shields take their arms from
"""
import numpy as np
from paint import Sheet, hand_painted

BLACK, WHITE, SMOKE, FLAME, EMBER = (24, 22, 23), (198, 192, 178), (98, 101, 104), (176, 62, 24), (206, 128, 44)
YELLOW, RUSTED, SCARLET, DEEP_RED, SILVER = (172, 134, 54), (112, 56, 32), (122, 28, 24), (84, 20, 19), (164, 166, 166)
SKY, GOLD, ORANGE, GREEN, SEA, FALCON_BLUE, BLOOD = (92, 134, 162), (178, 134, 50), (154, 82, 36), (40, 72, 46), (42, 96, 92), (88, 128, 160), (140, 24, 22)


def curve(pts, n=14):
    """a smooth line through the points"""
    p = np.asarray(pts, float); p = np.r_[2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]]; t = np.linspace(0, 1, n, endpoint=False)[:, None]; out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]): out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.r_[np.concatenate(out), p[-2:-1]]
class Pen:
    """draws in units of s about (x, y), turned by a degrees, mirrored if flip is -1"""
    def __init__(p, S, x, y, s, a=0., flip=1): p.S, p.o, p.s, p.f = S, np.array([x, y]), s, flip; c, d = np.cos(np.radians(a)), np.sin(np.radians(a)); p.R = np.array([[c, d], [-d, c]])
    def at(p, q): return (np.atleast_2d(np.asarray(q, float)) * [p.f, 1]) @ p.R * p.s + p.o
    def shape(p, q, c, smooth=False): p.S.poly(p.at(curve(q) if smooth else q), c)
    def disc(p, x, y, r, c): (a, b), = p.at((x, y)); p.S.disc(a, b, r * p.s, c)
    def stroke(p, q, w, c):
        """a smooth line that swells and thins: w gives half widths along it"""
        q = curve(q); w = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(w)), w)[:, None]; t = np.gradient(q, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9; n = np.c_[-t[:, 1], t[:, 0]]; p.shape(np.r_[q + n * w, (q - n * w)[::-1]], c); [p.disc(*q[i], w[i, 0], c) for i in (0, -1)]


# ------------------------------------------------------------------ charges, each about 2 units tall
def tower(p, c, dark, flames=True):
    """a stepped beacon tower, burning at the top"""
    for x0, x1, y0, y1 in ((.44, .40, -1., -.52), (.33, .29, -.52, .02), (.225, .195, .02, .44)): p.shape([(-x0, y0), (x0, y0), (x1, y1), (-x1, y1)], c); w = x1 + .055; p.shape([(-w, y1 - .035), (w, y1 - .035), (w, y1 + .03), (-w, y1 + .03)], c); p.shape([(-w, y1 - .060), (w, y1 - .060), (w, y1 - .035), (-w, y1 - .035)], dark)
    p.shape([(-.52, -1.), (.52, -1.), (.52, -.93), (-.52, -.93)], c)
    for k in (-1, 0, 1): p.shape([(k * .20 - .055, .46), (k * .20 + .055, .46), (k * .20 + .055, .56), (k * .20 - .055, .56)], c)
    p.shape([(-.11, -1.), (.11, -1.), (.11, -.80), (.06, -.72), (0, -.69), (-.06, -.72), (-.11, -.80)], dark); [p.shape([(x - .022, y), (x + .022, y), (x + .022, y + .14), (x - .022, y + .14)], dark) for x, y in ((0, -.34), (-.15, -.20), (.15, -.20), (0, .14))]
    if flames:
        for q, h, w, c2 in ((-.16, .30, .085, FLAME), (.16, .32, .085, FLAME), (0, .52, .13, FLAME), (.01, .30, .065, EMBER)): p.stroke([(q, .56), (q + .035, .56 + h * .42), (q - .035, .56 + h * .75), (q + .02, .56 + h)], (w, w * .92, w * .42, .004), c2)
def castle(p, c, ground):
    p.shape([(-.62, -.8), (.62, -.8), (.62, .18), (-.62, .18)], c); [p.shape([(x - w, -.8), (x + w, -.8), (x + w, h), (x - w, h)], c) for x, w, h in ((-.58, .22, .46), (.58, .22, .46), (0, .24, .72))]
    for x, w, h in ((-.58, .27, .46), (.58, .27, .46), (0, .29, .72)): p.shape([(x - w, h), (x + w, h), (x + w, h + .10), (x - w, h + .10)], c); [p.shape([(x + k * w * .78 - .06, h + .08), (x + k * w * .78 + .06, h + .08), (x + k * w * .78 + .06, h + .24), (x + k * w * .78 - .06, h + .24)], c) for k in (-1, 0, 1)]
    p.shape([(-.15, -.8), (.15, -.8), (.15, -.42), (.10, -.30), (0, -.24), (-.10, -.30), (-.15, -.42)], ground); [p.shape([(x - .035, y), (x + .035, y), (x + .035, y + .2), (x - .035, y + .2)], ground) for x, y in ((-.58, .1), (.58, .1), (0, .28))]
def longaxe(p, blade, shaft):
    p.stroke([(0, -1.05), (0, 0), (0, 1.02)], (.034, .034, .034), shaft); p.shape(np.r_[curve([(.02, .90), (.16, .90), (.34, 1.02)]), curve([(.34, 1.02), (.45, .76), (.40, .40)]), curve([(.40, .40), (.20, .60), (.02, .64)])], blade); p.shape([(-.02, .84), (-.17, .80), (-.17, .74), (-.02, .70)], blade); p.shape([(-.035, 1.0), (.035, 1.0), (0, 1.16)], blade)
def crown(p, c, ground):
    p.shape([(-.62, -.38), (.62, -.38), (.66, -.12), (-.66, -.12)], c); p.shape([(-.66, -.08), (-.80, .50), (-.44, .10), (-.30, .62), (-.10, .12), (0, .74), (.10, .12), (.30, .62), (.44, .10), (.80, .50), (.66, -.08)], c); [p.disc(x, y, .065, c) for x, y in ((-.80, .54), (-.30, .66), (0, .80), (.30, .66), (.80, .54))]; [p.disc(x, -.25, .05, ground) for x in (-.40, -.13, .13, .40)]
def raven(p, c):
    """flying, seen from the side, wings raised"""
    p.stroke([(-.95, -.10), (-.45, -.04), (.10, .02), (.52, .16)], (.13, .10, .20, .11), c); p.disc(.58, .20, .135, c); p.shape([(.66, .28), (.98, .14), (.66, .10)], c)
    for root, tips in (((-.05, .10), ((-.62, .98), (-.42, 1.02), (-.20, .98), (.02, .86))), ((.20, .10), ((.42, .92), (.56, .84), (.66, .70), (.70, .54)))):
        for i, t in enumerate(tips): m = ((root[0] + t[0]) / 2 + .10, (root[1] + t[1]) / 2 + .02); p.stroke([root, m, t], (.12, .10, .018), c)
def weirwood(p, c):
    """a dead tree: a thick trunk, bare forking limbs and spread roots"""
    p.stroke([(0, -.80), (-.03, -.35), (.02, .10)], (.15, .095, .10), c)
    for f in (-1, 1): q = Pen(p.S, *p.o, p.s, 0, f); [q.stroke(a, w, c) for a, w in (([(0, -.70), (.18, -.88), (.42, -.92)], (.08, .05, .008)), ([(0, -.72), (.08, -.92), (.16, -1.0)], (.07, .04, .008)), ([(0, .02), (.22, .24), (.50, .30), (.80, .48)], (.075, .055, .038, .008)), ([(.22, .23), (.30, .50), (.52, .72)], (.045, .033, .007)), ([(.50, .30), (.70, .22), (.88, .24)], (.032, .022, .006)), ([(0, .06), (.05, .42), (.18, .70), (.16, .98)], (.075, .05, .032, .007)), ([(.09, .52), (.0, .74), (.03, .92)], (.032, .02, .006)), ([(.30, .50), (.27, .70), (.34, .86)], (.026, .018, .005)), ([(.03, -.12), (.25, -.02), (.44, -.05), (.62, .04)], (.045, .032, .02, .005)))]
def caltrop(p, c):
    for a in (0, 122, 238): d = np.array([np.sin(np.radians(a)), np.cos(np.radians(a))]); n = np.array([d[1], -d[0]]); p.shape([n * .13, d * 1., -n * .13], c)
    p.shape([(-.10, .05), (.62, -.02), (-.02, -.14)], c); p.disc(0, 0, .15, c)
def dragon(p, c, ground):
    """three heads on one body, wings raised and spread, tail in a loop below. Ours, drawn to read from across a field"""
    for f in (-1, 1):
        q = Pen(p.S, *p.o, p.s, 0, f); fingers = [(.96, .52), (1.02, .10), (.80, -.22), (.50, -.38)]; wrist = np.array((.50, .66)); edge = [(.10, .08), (.26, .46), tuple(wrist)]; web = [tuple(wrist)]
        for a, b in zip(fingers, fingers[1:] + [(.12, -.30)]): m = (np.array(a) + b) / 2; web += [a] + [tuple(z) for z in curve([a, m + (wrist - m) * .30, b])[1:-1]]
        q.shape(np.r_[curve(edge), web, [(.12, -.30)]], c); q.stroke([(.52, .64), (.56, .74), (.52, .84)], (.03, .025, .004), c)
        for t in fingers[:-1]: q.stroke([tuple(wrist - .02), tuple((wrist + t) / 2 + (.02, .0)), tuple(np.array(t) * .96)], (.013, .010, .003), ground)
        q.stroke([(.07, .16), (.20, .44), (.20, .66), (.33, .86)], (.085, .065, .052, .055), c); head(Pen(p.S, *q.at((.33, .87))[0], p.s, 0, f), c, ground)
        q.stroke([(.08, -.34), (.26, -.46), (.22, -.64)], (.09, .06, .03), c); [q.stroke([(.22, -.62), (.22 + g, -.70), (.22 + g * 1.4, -.78)], (.026, .02, .003), c) for g in (-.07, .02, .10)]
    p.stroke([(0, .95), (-.015, .60), (0, .30), (0, -.05), (0, -.40)], (.06, .062, .085, .155, .10), c); head(Pen(p.S, *p.at((0, .97))[0], p.s * 1.05, 62, 1), c, ground)
    p.stroke([(0, -.36), (-.02, -.62), (-.20, -.84), (-.02, -1.02), (.24, -.92), (.40, -.98)], (.10, .068, .048, .038, .028, .012), c); p.shape(p_tip := [(.36, -1.06), (.60, -1.0), (.40, -.90)], c); [p.stroke([(-.085 + .02 * abs(y), y), (0, y - .035), (.085 - .02 * abs(y), y)], (.004, .008, .004), ground) for y in (.10, 0., -.10, -.20, -.30)]
def head(q, c, ground):
    q.stroke([(.27, -.035), (.42, .01), (.54, -.05), (.72, .05)], (.012, .050, .038, .004), c); q.stroke([(.38, -.02), (.50, -.10), (.63, -.11)], (.02, .028, .004), c); q.stroke([(.38, .02), (.48, .09), (.58, .13)], (.02, .025, .004), c)      # fire
    q.shape(curve([(-.09, -.04), (-.07, .08), (.05, .10), (.17, .055), (.30, .05), (.31, .005), (.17, -.005), (.10, -.01)]), c); q.shape(curve([(.0, -.03), (.12, -.035), (.24, -.075), (.22, -.105), (.08, -.10), (-.06, -.08)]), c); q.shape([(-.05, .07), (-.24, .19), (-.09, .0)], c); q.shape([(-.06, .02), (-.22, .05), (-.08, -.05)], c); q.disc(.07, .055, .017, ground)
def seahorse(p, c, ground):
    p.stroke([(.02, .66), (-.10, .44), (-.20, .12), (-.02, -.18), (.10, -.44), (.02, -.74), (-.20, -.78), (-.24, -.60), (-.12, -.56)], (.12, .15, .22, .20, .13, .085, .055, .04, .02), c); p.stroke([(-.02, .72), (.22, .66), (.48, .54)], (.17, .075, .05), c); [p.shape([(x, y), (x - .20, y + .13), (x + .05, y + .15)], c) for x, y in ((-.02, .78), (-.16, .56), (-.28, .32))]; p.shape(curve([(-.34, .20), (-.66, .30), (-.58, .02), (-.62, -.18), (-.26, -.10)]), c); p.disc(.06, .74, .035, ground); [p.stroke([(-.32 + .2 * q, .10 - .16 * q), (-.14 + .16 * q, .02 - .18 * q), (.0 + .13 * q, .02 - .15 * q)], (.006, .012, .006), ground) for q in range(4)]
def falcon(p, moon, c):
    """a falcon flying across a full moon"""
    p.disc(0, 0, .94, moon); p.stroke([(-.62, -.30), (-.28, -.10), (.10, .04), (.42, .16)], (.05, .11, .15, .09), c); p.disc(.50, .20, .115, c); p.shape([(.57, .29), (.77, .16), (.57, .11)], c); [p.stroke([(-.42, -.18), (-.66, -.34 + g * .5), (-.80, -.42 + g)], (.07, .055, .03), c) for g in (-.10, .02, .14)]
    for root, tips in (((.10, .08), ((-.62, .54), (-.50, .66), (-.34, .74), (-.16, .78), (.02, .78))), ((.14, .02), ((.16, -.74), (.30, -.70), (.43, -.62), (.54, -.50)))):
        for t in tips: m = ((root[0] + t[0]) / 2 + .12, (root[1] + t[1]) / 2 + .02); p.stroke([root, m, t], (.13, .11, .016), c)

# ------------------------------------------------------------------ houses
def ground(S, c): S.im.paste(c, [0, 0, *S.im.size])
def room(S): return min(S.w, S.h * .80) / 2                                # how large one charge may be, half its height
def lift_(S): return .06 * S.h if S.h > S.w * 1.2 else 0.                     # tall shapes carry their charge above the middle
def dustin(S):
    ground(S, YELLOW); r = min(S.w * .60, S.h * .44); y = lift_(S) * .3; [longaxe(Pen(S, 0, y - r * .10, r * .90, -40 * f, f), RUSTED, BLACK) for f in (1, -1)]; crown(Pen(S, 0, y + r * .66, r * .29), BLACK, YELLOW)
def blackwood(S):
    ground(S, SCARLET); y = lift_(S); r = room(S); w, h = r * .56, r * .68; e = np.r_[[(-1, .92), (1, .92)], curve([(1, .92), (.97, .0), (.62, -.62), (0, -1)]), curve([(0, -1), (-.62, -.62), (-.97, .0), (-1, .92)])] * [w, h] + [0, y]; S.poly(e, BLACK); weirwood(Pen(S, 0, y + h * .02, h * .80), WHITE)
    n = 11
    for i in range(n):
        a = (i + .5) / n * 2 * np.pi; R = np.array([np.sin(a) * min(S.w * .5 - r * .16, r * .83), np.cos(a) * (r * .86 if S.h < S.w * 1.2 else r * 1.02) + y]); raven(Pen(S, *R, r * .145, (13 * i) % 40 - 20, 1 if np.sin(a) < 0 else -1), BLACK)
    if S.h > S.w * 1.2: [raven(Pen(S, x * S.w, -S.h * v, r * .15, t, f), BLACK) for x, v, t, f in ((-.22, .36, 10, 1), (.20, .33, -14, -1), (.0, .425, 6, 1), (-.31, .27, -8, 1), (.33, .24, 5, -1))]
def footly(S):
    ground(S, BLACK); rng = np.random.default_rng(4); d = min(S.w, S.h) * .235; k = 0
    for i in range(-3, 4):
        for j in range(-6, 7): x, y = (i + .5 * (j % 2)) * d + rng.normal(0, .06) * d, j * d * .86 + rng.normal(0, .06) * d; caltrop(Pen(S, x, y, d * .34, rng.uniform(-40, 40)), SILVER)
def three_heads(S, c): ground(S, BLACK); r = min(S.w * .45, S.h * (.40 if S.h > S.w * 1.2 else .37)); dragon(Pen(S, 0, lift_(S) - r * .20, r * .80), c, BLACK)
def rhaenyra(S):
    y = lift_(S) * .3; W, H = S.w, S.h; q = min(W * .25, H * .24)
    for x0, y0, c in ((-W, y, BLACK), (0, y, FALCON_BLUE), (-W, y - H, SEA), (0, y - H, BLACK)): S.poly([(x0, y0), (x0 + W, y0), (x0 + W, y0 + H), (x0, y0 + H)], c)
    u = min(W * .21, H * .195); x = W * .238; top, low = y + min((H / 2 - y) / 2, u * 1.30), y - min((H / 2 + y) / 2, u * 1.24)
    dragon(Pen(S, -x, top - u * .24, u * .82), BLOOD, BLACK); falcon(Pen(S, x, top, u), WHITE, FALCON_BLUE); dragon(Pen(S, x, low - u * .24, u * .82), BLOOD, BLACK); seahorse(Pen(S, -x + u * .08, low, u), SILVER, SEA)
def plain(c): return lambda S: ground(S, c)
def halves(a, b): return lambda S: (ground(S, a), S.poly([(0, -S.h), (S.w, -S.h), (S.w, S.h), (0, S.h)], b))
def band(a, b): return lambda S: (ground(S, a), S.poly([(-S.w, S.h * .02), (S.w, S.h * .02), (S.w, S.h * .22), (-S.w, S.h * .22)], b))
def hightower(S): ground(S, SMOKE); r = min(S.w * .60, S.h * .44); tower(Pen(S, 0, lift_(S) * .8 - r * .03, r * .86), WHITE, SMOKE)
def hightower_pale(S): ground(S, WHITE); S.poly([(-S.w * .26, -S.h), (S.w * .26, -S.h), (S.w * .26, S.h), (-S.w * .26, S.h)], SMOKE); r = min(S.w * .42, S.h * .40); tower(Pen(S, 0, lift_(S) * .8, r * .86), WHITE, SMOKE)
def roxton(S):
    ground(S, SKY); y = lift_(S); L = np.hypot(S.w, S.w) * .46; n = 9; R = L / n * 1.36; wd = R * .30
    for f in (1, -1):
        c = [np.array([f * t, t]) * L / np.sqrt(2) + [0, y] for t in np.linspace(-1, 1, n)]
        for q in c: S.ring(*q, R, wd * 1.55, (112, 78, 30)); S.ring(*q, R, wd, GOLD)
        a = np.linspace(-.5, .5, 14) + np.arctan2(f, 1) - .95                     # each ring passes over the last on one side and under it on the other
        for q in c[1:]: p = np.c_[q[0] - np.sin(a) * R, q[1] - np.cos(a) * R]; S.line(p, wd * 1.55, (112, 78, 30)); S.line(p, wd, GOLD)
def peake(S):
    ground(S, ORANGE); y = lift_(S); r = room(S)
    for a, b in ((-.42, .36), (.42, .36), (0, -.42)): castle(Pen(S, a * r * 1.02, y + b * r, r * .375), BLACK, ORANGE)

ORDER = [('dustin', dustin), ('blackwood', blackwood), ('footly', footly), ('rhaenyra', rhaenyra), ('river_red', plain(DEEP_RED)), ('river_black', plain((34, 30, 30))), ('river_halves', halves(DEEP_RED, (34, 30, 30))), ('river_band', band((34, 30, 30), DEEP_RED)),
         ('hightower', hightower), ('hightower_pale', hightower_pale), ('roxton', roxton), ('peake', peake), ('aegon', lambda S: three_heads(S, GOLD)), ('grey', plain(SMOKE)), ('white', plain(WHITE)), ('green_band', band(SMOKE, GREEN))]
HOUSES = dict(ORDER)
SHAPES = ((.80, .80), (.60, 1.05))                                          # what a round and a tall shield measure
def painting(house, w, h, ppm, seed=0, streak=.09): S = Sheet(w, h, ppm, BLACK); HOUSES[house](S); return hand_painted(S, seed, .0016, streak)


# ------------------------------------------------------------------ the texture the game uses
# The order of Core/StrandHouses.h: four houses of the Blacks, then four of the Greens.
IN_GAME = ('footly', 'dustin', 'blackwood', 'rhaenyra', 'hightower', 'roxton', 'peake', 'aegon')
BANNER, HEATER, ROUND = (1.49, 2.02), (.54, .82), (.74, .74)                 # metres, as BuildStandard and tools/battle/close_weapons.py make them
SIDES = ((96, 16, 15), (22, 66, 36))                                        # the red of the Blacks and the green of the Greens, round every banner and shield


def heater_edge(x, up):
    """Where a point lies on a heater shield: 0 in the middle, 1 at the rim. Up is measured from the boss."""
    narrow = np.maximum(.12, 1 + .9 * np.minimum(0, up / .52)) ** .45
    return np.hypot(x / (.27 * narrow), np.where(up > 0, up / .30, up / .52))


def cell(house, side, size, kind, seed):
    """One house on a banner, a heater or a round shield, edged in its side's colour and stretched over a square."""
    from PIL import Image
    w, h = kind
    ppm = size / min(w, h)
    art = painting(house, w, h, ppm, seed, .11 if kind == BANNER else .16)
    rows, columns = art.shape[:2]
    x = (np.arange(columns) + .5) / columns * w - w / 2
    down = ((np.arange(rows) + .5) / rows * h)[:, None]
    if kind == BANNER:
        inside = np.minimum(np.minimum(x + w / 2, w / 2 - x), np.minimum(down, h - down))
        edge, line = .085, .012
    else:
        inside = (.37 - np.hypot(x, down - .37)) if kind == ROUND else (1 - heater_edge(x, .30 - down)) * .27
        edge, line = .054 if kind == ROUND else .042, .006      # the outer 4.5 cm of a round shield are pinched together at its sides
    soft = 1.5 / ppm
    border = np.clip((edge - inside) / soft + .5, 0, 1)[..., None]
    gilt = np.clip((line - np.abs(inside - edge)) / soft + .5, 0, 1)[..., None]
    brushed = art.mean(-1, keepdims=True) / max(float(art.mean()), .01)
    brushed = 1 + .10 * np.clip(brushed - 1, -1, 1)
    art = art + (np.array(SIDES[side]) / 255 * brushed - art) * border
    art = art + (np.array((168, 128, 52)) / 255 - art) * gilt
    return np.asarray(Image.fromarray((np.clip(art, 0, 1) * 255 + .5).astype(np.uint8)).resize((size, size), Image.LANCZOS))


def game_texture(size=1024):
    """Four across: the banners of the Blacks, those of the Greens, the Blacks' heaters and the Greens' round shields."""
    out = np.zeros((4 * size, 4 * size, 3), np.uint8)
    for i, house in enumerate(IN_GAME):
        side, column = divmod(i, 4)
        for row, kind in ((side, BANNER), (2 + side, ROUND if side else HEATER)):
            out[row * size:(row + 1) * size, column * size:(column + 1) * size] = cell(house, side, size, kind, 300 + 8 * row + column)
    return out


if __name__ == '__main__':
    import os, sys
    from PIL import Image
    if sys.argv[1] == '--game':
        here = os.path.dirname(os.path.abspath(__file__))
        Image.fromarray(game_texture()).save(os.path.join(here, '../../unreal/Strand/Art/Textures/T_HouseArms.jpg'), quality=91, subsampling=0)
        raise SystemExit
    page = Image.new('RGB', (8 * 310, 2 * (310 + 535)), (70, 68, 64))
    for i, (n, _) in enumerate(ORDER):
        for k, (w, h) in enumerate(SHAPES): a = Image.fromarray((painting(n, w, h, 375 if k == 0 else 500, i) * 255).astype(np.uint8)); page.paste(a, (i % 8 * 310 + 5, i // 8 * 845 + k * 310 + 5))
    page.save(sys.argv[1], quality=92)
