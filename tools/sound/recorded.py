"""Sounds built from real recordings: some 140 CC0 clips from Freesound, taken from the FSD50K collection.

fetch.py downloads them. Every clip used is noted in USED, and build.py lists them in SOURCES.md with their authors.
"""
import functools, os
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
from synth import SR, band, finish, hit, loop, noise, place, rng, room, seconds, wander

CLIPS = os.environ.get('STRAND_RECORDINGS', '/tmp/fsd/clips'); USED = set()


@functools.lru_cache(None)
def clip(i, low=70):
    x, rate = sf.read(f'{CLIPS}/{i}.wav'); x = x if x.ndim == 1 else x.mean(1); x = band(resample_poly(x, SR // 300, rate // 300) if rate != SR else x, low); return x / np.max(np.abs(x))


@functools.lru_cache(None)
def cuts(i, low=70, floor=-26, gap=0.12, shortest=0.03, longest=9.0):
    """The separate sounds in a clip, each trimmed, faded and brought to full level."""
    x = clip(i, low); h = SR // 100; e = np.sqrt(np.convolve(x ** 2, np.ones(2 * h) / (2 * h), 'same')[::h]); on = np.flatnonzero(e > e.max() * 10 ** (floor / 20)); runs = []
    for k in on:
        if runs and k - runs[-1][1] <= gap * 100: runs[-1][1] = k
        else: runs.append([k, k])
    out = []
    for a, b in runs:
        if not shortest <= (b - a + 1) / 100 <= longest: continue
        y = x[max(0, a * h - h):min(len(x), (b + 4) * h)].copy(); n = min(len(y) // 4, h); y[:n // 4] *= np.linspace(0, 1, n // 4); y[-n:] *= np.linspace(1, 0, n); p = np.max(np.abs(y))
        if p > 0.12: out.append(y / p)
    return tuple(out)


def speed(x, s):
    """Faster is also higher, as with tape."""
    q = np.arange(int(len(x) / s) - 1) * s; k = q.astype(int); f = q - k; return (band(x, None, 0.45 * SR / s, 4) if s > 1.05 else x)[k] * (1 - f) + x[np.minimum(k + 1, len(x) - 1)] * f


class Pool:
    """All the cuts of some clips. pick() takes one and shifts it a little, so that a few recordings give many variations."""
    def __init__(self, ids, low=70, **how): self.ids, self.low, self.how = ids.split(), low, how

    def all(self): USED.update(self.ids); return [c for i in self.ids for c in cuts(i, self.low, **self.how)]

    def pick(self, r, slow=0.92, fast=1.08): a = self.all(); return speed(a[r.integers(len(a))], r.uniform(slow, fast))

    def nth(self, n, r, slow=0.95, fast=1.05): a = self.all(); return speed(a[n % len(a)], r.uniform(slow, fast))


def lay(length, *parts):
    """parts: (sound, start in seconds, loudness)"""
    out = np.zeros(int(length * SR))
    for x, at, g in parts: place(out, x, at, g)
    return out


def tight(x, seconds_, tail=0.05): n = min(len(x), int(seconds_ * SR)); y = x[:n].copy(); f = min(n, int(tail * SR)); y[-f:] *= np.linspace(1, 0, f); return y


PLATE = Pool('386129 386130 386108 386109 386111 386113 386114', 300); STEEL = Pool('340493 386196 386214 386215', 400); KNIFE = Pool('259556 86142', 1500); SCRAPE = Pool('394338 340606', 1500)
CHOP = Pool('386223 386224 386226', 90); PLANK = Pool('349271 349272 54850', 90, longest=1.6); POUND = Pool('250539', 50)
CHAIN = Pool('340534 386213 386218 340574', 300); LINKS = Pool('431156 340576 405043', 1500, shortest=0.05, longest=0.7)
PUNCH = Pool('209393 413292', 60); SPLAT = Pool('360942 361030', 120); BODY = Pool('346692 346693 346694 346695 187136', 40)
LONGBOW = Pool('394178 394185 394180', 80, floor=-42); FLYBY = Pool('394004', 300, floor=-42); SWISH = Pool('60002 60003 60004 60005 60007 60013 60023 59992', 150); BLADE = Pool('395264 395265 395266', 200)
TURF = Pool('48248 395564', 150, floor=-19, gap=0.05, longest=0.5); STRAW = Pool('155920', 600, floor=-15, gap=0.05, longest=0.6); MUD = Pool('30934', 90, gap=0.08, longest=1.2); PUDDLE = Pool('249911', 120, floor=-40, gap=0.2, longest=2.0)
YELL = Pool('249807 396799 416537 416538 416545 243380 249791 104028 104029 219815 398007', 110, longest=3.2); CRY = Pool('345450 243380 249791 391362 336537 104028 402861', 120, longest=3.4); GRUNT = Pool('427972 218894 218895 128227 329908 256603 399626', 90, longest=1.6)
LION = Pool('69571', 40, floor=-24, gap=0.2, shortest=0.6); SCREAM = Pool('365134', 150, floor=-24, gap=0.2, shortest=0.9); BEAST = Pool('410343 326743 320345 185069', 35, floor=-24, gap=0.3, shortest=0.7); REPTILE = Pool('253945 154637', 120, floor=-24, gap=0.3, shortest=0.6); TRUMPET = Pool('350424 350415', 150, floor=-20, gap=0.2, shortest=0.8)
WING = Pool('244976 244977 244978 244979', 28, floor=-30, gap=0.3); CLOTH = Pool('389170', 120); CRACK = Pool('109359', 60, gap=0.05); HINGE = Pool('104098 104097 399449 376477', 100, floor=-28, gap=0.3, shortest=0.6); DOOR = Pool('402465', 40, gap=0.1); THUMP = Pool('401041', 30); CYMBALA = Pool('144494', 100, floor=-40); CAMPANILE = Pool('57197', 100, floor=-34, gap=0.3, longest=30); PAVING = Pool('422756 422762', 90, gap=0.05); BOARDS = Pool('405112', 60); SPLINTER = Pool('395423', 300); CROW = Pool('389609 54973', 300, floor=-22, gap=0.15); IGNITE = Pool('386164 386379 214456', 30, longest=7)


def clash(r, k, heavy=False):
    s = (0.82, 1.02) if heavy else (1.05, 1.5); a, b = PLATE.nth(k, r, *s), STEEL.pick(r, *s); n = 1.5 if heavy else 1.0
    x = lay(n, (tight(a, n - 0.05, 0.5), 0, 1), (tight(b, 0.5, 0.2), r.uniform(0, 0.012), 0.6), (tight(KNIFE.pick(r, 0.9, 1.3), 0.35), 0.004, 0.45), (tight(SCRAPE.pick(r, 0.9, 1.2), 0.3, 0.1), 0.03, 0.22))
    if heavy: place(x, tight(CHOP.pick(r, 0.7, 0.9), 0.2), 0, 0.5)
    return finish(room(r, x, 0.8, 0.10), drive=0.6)


def shield(r, k): return finish(room(r, lay(0.8, (tight(CHOP.nth(k, r, 0.72, 0.95), 0.3, 0.1), 0, 1), (tight(PLANK.pick(r, 0.8, 1.0), 0.35, 0.15), 0.004, 0.6), (tight(POUND.pick(r, 0.8, 1), 0.3), 0, 0.9), (tight(CHAIN.pick(r), 0.25, 0.1), 0.01, 0.12), (tight(STEEL.pick(r, 0.9, 1.3), 0.2, 0.1), 0, 0.2)), 0.6, 0.08), drive=0.8)


def armor(r, k): return finish(room(r, lay(0.7, (tight(CHAIN.nth(k, r, 0.95, 1.2), 0.45, 0.2), 0, 0.75), (tight(PUNCH.pick(r, 0.7, 0.9), 0.3, 0.1), 0, 1), (tight(PLATE.pick(r, 0.7, 0.95), 0.14, 0.1), 0, 0.35)), 0.5, 0.06), drive=0.8)


def flesh(r, k): return finish(lay(0.55, (tight(PUNCH.nth(k, r, 0.65, 0.85), 0.35, 0.1), 0, 1), (tight(SPLAT.pick(r, 0.8, 1.2), 0.3, 0.12), 0.01, 0.35), (tight(BODY.pick(r, 1, 1.3), 0.3, 0.1), 0, 0.5)), drive=0.6)


def fall(r, k): return finish(lay(1.3, (tight(BODY.nth(k, r, 0.8, 1), 1.0, 0.3), 0, 1), (tight(CHAIN.pick(r, 0.8, 1), 0.6, 0.3), r.uniform(0.02, 0.1), 0.35), (tight(LINKS.pick(r), 0.5, 0.2), r.uniform(0.25, 0.4), 0.25), (MUD.pick(r, 0.7, 0.9), 0.03, 0.25)), drive=0.4)


def swing(r, k, heavy=False): s = (0.6, 0.75) if heavy else (0.9, 1.15); return finish(lay(0.75 if heavy else 0.5, (SWISH.nth(k, r, *s), 0, 1), (tight(BLADE.pick(r, *s), 0.6, 0.2), 0, 0.4)), 0.7)


def mail(r, k): return finish(lay(0.6, (tight(LINKS.nth(k * 5, r, 0.85, 1.05), 0.4, 0.2), 0, 1), (tight(LINKS.pick(r, 0.8, 1), 0.3, 0.1), r.uniform(0.05, 0.15), 0.6)), 0.6)


def bow(r, k): return finish(tight(LONGBOW.nth(k, r, 0.86, 1.08), 0.5, 0.15), 0.8)


def flyby(r, k):
    x = FLYBY.nth(k, r, 0.9, 1.25); air = band(noise(r, len(x) / SR + 0.01), 2200, 7000)[:len(x)]; e = np.sqrt(band(x * x, None, 20) .clip(0)); return finish(x + 0.5 * air * e / max(1e-6, np.std(air)), 0.65)


def arrow_wood(r, k): t = seconds(0.35); return finish(lay(0.5, (tight(CHOP.nth(k, r, 1.15, 1.45), 0.16, 0.08), 0, 1), (np.sin(2 * np.pi * r.uniform(170, 240) * t) * np.sin(2 * np.pi * 27 * t) * hit(0.35, 0.002, 0.22), 0.004, 0.22)), 0.75)


def step(r, k, ground):
    p = {'grass': TURF, 'mud': MUD, 'water': PUDDLE, 'stone': PAVING}[ground]; parts = [(tight(p.nth(k, r, 0.8, 1.05), 0.55, 0.15), 0, 1), (tight(BODY.pick(r, 1.2, 1.6), 0.15, 0.08), 0, 0.3 if ground != 'water' else 0.15)]
    if ground == 'grass': parts += [(tight(STRAW.pick(r, 0.8, 1.1), 0.3, 0.12), 0.01, 0.4), (tight(MUD.pick(r, 0.8, 1.0), 0.2, 0.1), 0, 0.3)]
    return finish(lay(0.6, *parts), 0.7)


def shout(r, k): return finish(room(r, tight(YELL.nth(k, r, 0.8, 0.98), 2.2, 0.25), 0.7, 0.07), 0.8, drive=0.5)
def cry(r, k): return finish(room(r, tight(CRY.nth(k, r, 0.76, 0.92), 1.9, 0.35), 0.7, 0.07), 0.8, drive=0.3)
def grunt(r, k): return finish(tight(GRUNT.nth(k * 3, r, 0.86, 1.02), 1.0, 0.15), 0.75, drive=0.3)


# what each dragon's voice is made of: the pools, how loud each is and how far its recordings are slowed down
VOICES = {'ashwing': ((SCREAM, 1, 1.25, 1.45), (REPTILE, 0.7, 0.95, 1.15), (TRUMPET, 0.35, 1.15, 1.3)), 'cindermaw': ((BEAST, 1, 0.5, 0.58), (LION, 0.7, 0.42, 0.5), (REPTILE, 0.5, 0.5, 0.6))}
WINGS = {'ashwing': (0.95, 1.1), 'cindermaw': (0.38, 0.45)}; FLAMES = {'ashwing': (1.05, 1.25), 'cindermaw': (0.45, 0.55)}


def roar(r, k, who):
    import world
    n = world.DRAGONS[who]['long'] + 0.4; parts = [(tight(world.roar(r, who), n, 0.8), 0, 0.45)]
    for j, (pool, g, *s) in enumerate(VOICES[who]):
        x = pool.nth(k * 2 + j, r, *s)
        while len(x) < 0.6 * n * SR: y = pool.pick(r, *s); m = min(len(x), len(y)) // 4; z = np.linspace(0, 1, m); x = np.concatenate([x[:-m], x[-m:] * np.sqrt(1 - z) + y[:m] * np.sqrt(z), y[m:]])      # one breath out of several calls
        parts.append((tight(x, n - 0.1 * j, 0.6), 0.06 * j, g))
    out = lay(n + 0.2, *parts); return finish(room(r, np.tanh(out * 1.3), 2.8, 0.4, 2800), 0.95, fade=0.3)


def flap(r, k, who): import world; s = WINGS[who]; n = world.DRAGONS[who]['wing'] + 0.2; return finish(lay(n, (tight(WING.nth(k, r, *s), n, 0.3), 0, 1), (CLOTH.pick(r, *s), 0.05, 0.55), (world.flap(r, who), 0, 0.5)), 0.9, drive=0.6)


def tile(i, length, s=1.0, low=60, fade=1.5, r=None):
    """A clip repeated without seams for as long as needed."""
    USED.add(i); x = clip(i, low)[int(0.1 * SR):-int(0.1 * SR)]; x = loop(speed(x, s), min(fade, len(x) / SR / 5)); x = x / np.std(x); return x[(np.arange(int(length * SR)) + (r.integers(len(x)) if r else 0)) % len(x)]


def fire_start(r, k, who): import world; return finish(lay(1.6, (tight(IGNITE.nth(k, r, *FLAMES[who]), 1.4, 0.8), 0, 1), (world.fire_start(r, who), 0, 0.6)), 0.95, drive=0.8)


def breath(r, who, length=9):
    import world
    n = length + 1; s = np.mean(FLAMES[who]) ** 0.7; x = 1.0 * tile('387924', n, s, 32, r=r) + 0.8 * tile('395883', n, s * 0.8, 60, r=r); m = np.tile(world.breath(r, who), 3)[:len(x)]; return finish(loop(np.tanh((x / np.std(x) + 0.9 * m / np.std(m)) * 0.5), 1), 0.9, fade=0)


def burning(r, length=14): n = length + 1; return finish(loop(np.tanh(0.35 * tile('394754', n, 0.85, 50, r=r) + 0.5 * tile('418274', n, 0.9, 80, r=r) + 0.4 * tile('400407', n, 0.8, 200, r=r)), 1), 0.7, fade=0)


def river(r, length=36):
    """The Mander: wide, slow and deep. The recordings are of smaller water, slowed down."""
    n = length + 4; return finish(loop(band(tile('420557', n, 0.62, 60, 2, r) + 0.8 * tile('349071', n, 0.55, 60, 2, r) + 0.5 * tile('411843', n, 0.8, 90, 2, r), None, 4500, 1) * wander(r, n, 0.3, 0.2, 1)[:int(n * SR)], 4), 0.7, fade=0)


def ford(r, length=24): n = length + 3; return finish(loop(tile('420554', n, 0.9, 90, 2, r) + 0.8 * tile('415151', n, 0.95, 100, 2, r) + 0.35 * tile('395417', n, 0.9, 300, 2, r), 3), 0.7, fade=0)


def meadow(r, length=45):
    """A wet morning: small birds, wind in the grass, and now and then a crow."""
    n = length + 3; x = 0.5 * tile('269178', n, 0.96, 1800, 1, r) + 0.12 * band(noise(r, n), 900, 5000)[:int(n * SR)] / 0.3 * wander(r, n, 0.5, 0.6, 1)[:int(n * SR)]; crows = np.zeros(len(x) + 9 * SR)
    for at in np.arange(4, length - 4, 9): at += r.uniform(0, 4); [place(crows, CROW.pick(r, 0.88, 0.96), at + 0.75 * j, 0.55) for j in range(r.integers(1, 4))]
    return finish(loop(x + room(r, band(crows, None, 3000, 1), 1.6, 0.6, 2500)[:len(x)], 3), 0.6, fade=0)


def bell(r, k): return finish(room(r, lay(5.5, (tight(CYMBALA.nth(0, r, 0.2498, 0.2502), 5.4, 3), 0, 1), (tight(CAMPANILE.nth(k, r, 0.74, 0.76), 4.5, 3), 0, 0.5)), 2.4, 0.25, 3000), 0.85, fade=0.6)


def bells(r, length=24):
    """The alarm: two bells rung as fast as men can pull, never quite together."""
    out = np.zeros(int((length + 9) * SR)); big, small = tight(CYMBALA.nth(0, r, 0.2498, 0.2502), 5, 3.5), tight(CYMBALA.nth(0, r, 0.3743, 0.3747), 4, 3)
    for x, beat, g in ((big, 1.21, 1), (small, 0.83, 0.75)):
        for at in np.arange(0, length + 3, beat): place(out, x, max(0, at + r.normal(0, 0.035)), g * r.uniform(0.75, 1))
    return finish(loop(room(r, out, 2.2, 0.35, 3200)[3 * SR:(length + 5) * SR], 2), 0.8, fade=0)


def gate(r):
    """The town's main gate: the bar is thrown down, then two heavy leaves groan open."""
    x = lay(6.5, (tight(PLANK.pick(r, 0.5, 0.6), 0.8, 0.4), 0.05, 0.8), (tight(THUMP.nth(0, r, 0.8, 0.9), 1.0, 0.4), 0.05, 1), (tight(CHAIN.pick(r, 0.6, 0.7), 1.2, 0.5), 0.3, 0.35))
    for at in (1.1, 1.7): x += lay(6.5, (tight(HINGE.nth(int(at * 2), r, 0.3, 0.38), 4, 0.8), at, 0.7), (tight(HINGE.pick(r, 0.42, 0.5), 3, 0.8), at + 0.9, 0.45))[:len(x)]
    place(x, tight(THUMP.nth(1, r, 0.6, 0.7), 1, 0.5), 5.0, 1); return finish(room(r, x, 1.6, 0.3), 0.9, drive=0.5)


def collapse(r, k):
    """A burning roof goes: the beams crack, then everything comes down."""
    n = 4.5; t = seconds(n); x = 0.9 * band(noise(r, n), 30, 320)[:len(t)] / 0.1 * 0.12 * np.clip((t - 0.7) / 0.35, 0, 1) * np.exp(-np.clip(t - 1.05, 0, None) / 0.8)
    for _ in range(5): place(x, tight(CRACK.pick(r, 0.45, 0.8), 0.6, 0.3), r.uniform(0, 0.8), r.uniform(0.5, 1))
    for _ in range(34): at = 0.75 + r.exponential(0.55); place(x, tight((PLANK, CHOP, CRACK, POUND, BODY)[r.integers(5)].pick(r, 0.4, 0.75), 0.6, 0.3), min(at, 3.7), r.uniform(0.25, 0.9) * np.exp(-(at - 0.75) / 1.4))
    place(x, tight(THUMP.nth(k, r, 0.5, 0.7), 1.5, 0.7), 0.95, 1.2); place(x, tight(IGNITE.nth(k, r, 0.5, 0.6), 2.5, 1.5), 1.1, 0.6); return finish(room(r, x[:len(t)], 1.8, 0.25, 3000), 0.95, drive=1.0, fade=0.4)


def ram(r, k):
    """An iron-shod trunk swung into the town's doors: the blow, the timber, the bar jumping in its irons."""
    x = lay(2.2, (tight(THUMP.nth(k, r, 0.75, 0.95), 1.4, 0.7), 0, 0.5), (tight(POUND.pick(r, 0.6, 0.8), 0.8, 0.4), 0, 0.6), (tight(PLANK.nth(k, r, 0.45, 0.6), 0.7, 0.3), 0.004, 1.2), (tight(CHOP.pick(r, 0.5, 0.6), 0.5, 0.2), 0.002, 1.1), (tight(CHAIN.pick(r, 0.7, 0.85), 0.9, 0.5), 0.05, 0.22))
    if r.random() < 0.6: place(x, tight(CRACK.pick(r, 0.5, 0.8), 0.5, 0.2), 0.03, 0.5)
    return finish(room(r, x, 1.4, 0.22, 3000), 0.95, drive=1.0, fade=0.3)


def hew(r, k): return finish(lay(0.9, (tight(CHOP.nth(k, r, 0.75, 0.95), 0.4, 0.2), 0, 1), (tight(PLANK.pick(r, 0.7, 0.9), 0.4, 0.2), 0.003, 0.5), (tight(CRACK.pick(r, 0.8, 1.1), 0.3, 0.15), 0.02, 0.35)), 0.85, drive=0.5)


def ladder_up(r, k):
    """A scaling ladder comes against the wall: its hooks bite on stone and the rails knock twice."""
    x = lay(2.0, (tight(HINGE.pick(r, 0.5, 0.6), 0.7, 0.3), 0, 0.4), (tight(PLANK.nth(k, r, 0.6, 0.75), 0.6, 0.3), 0.6, 1), (tight(STEEL.pick(r, 0.6, 0.8), 0.35, 0.2), 0.6, 0.35), (tight(PLANK.pick(r, 0.65, 0.8), 0.5, 0.2), 0.78, 0.5), (tight(CHOP.pick(r, 0.6, 0.7), 0.3, 0.15), 0.6, 0.5)); return finish(room(r, x, 0.9, 0.15), 0.9, drive=0.5)


def ladder_down(r, k):
    """It is thrown back: a creak, a long second of falling, and the crash of wood and men."""
    x = lay(3.6, (tight(HINGE.nth(k, r, 0.55, 0.7), 1.0, 0.4), 0, 0.5), (tight(CRY.nth(k, r, 0.8, 0.92), 1.3, 0.4), 0.35, 0.35), (tight(THUMP.pick(r, 0.7, 0.85), 0.9, 0.4), 1.4, 0.8))
    for j in range(8): place(x, tight((PLANK, CRACK, BODY, CHOP)[r.integers(4)].pick(r, 0.5, 0.8), 0.6, 0.3), 1.4 + r.exponential(0.16), r.uniform(0.4, 1))
    return finish(room(r, x[:int(3.6 * SR)], 1.0, 0.15), 0.95, drive=0.7, fade=0.3)


def rung(r, k): return finish(lay(0.5, (tight(BOARDS.nth(k, r, 0.95, 1.2), 0.3, 0.15), 0, 1), (tight(LINKS.pick(r, 0.8, 1), 0.3, 0.1), 0.03, 0.2)), 0.7)


def stones(r, k):
    """Rocks thrown down from the wall, breaking up at its foot."""
    x = lay(1.8, (tight(THUMP.pick(r, 1.0, 1.3), 0.6, 0.3), 0, 0.3), (tight(BODY.pick(r, 0.7, 0.9), 0.5, 0.2), 0, 0.5))
    for j in range(12): at = min(1.2, r.exponential(0.22)); place(x, tight(PAVING.pick(r, 0.55, 1.1), 0.25, 0.1), at, r.uniform(0.4, 1.1) * np.exp(-at))
    return finish(room(r, x[:int(1.8 * SR)], 0.8, 0.12), 0.9, drive=0.6)


def quench(r):
    """Water or wet hides on a fire: a hiss of steam that dies away."""
    t = seconds(2.4); x = band(noise(r, 2.4), 1800, 9000)[:len(t)] * np.exp(-t / 0.55) * np.minimum(1, t / 0.03) * wander(r, 2.4, 14, 0.5, 1)[:len(t)]; place(x, tight(PUDDLE.pick(r, 0.7, 0.8), 0.7, 0.3), 0, 0.8 * np.max(np.abs(x))); return finish(x, 0.8, fade=0.2)


def drum(r, k):
    """The war drum that beats the muster: a skin a metre across, struck with a padded stick."""
    n = 1.1; t = seconds(n); f = 57 * (1 + 0.35 * np.exp(-t * 28)); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * hit(n, 0.003, 0.33)[:len(t)] + 0.4 * np.sin(2 * np.pi * np.cumsum(f * 1.59) / SR) * hit(n, 0.002, 0.16)[:len(t)] + 0.25 * np.sin(2 * np.pi * np.cumsum(f * 2.14) / SR) * hit(n, 0.002, 0.09)[:len(t)]
    place(x, tight(POUND.nth(k, r, 0.9, 1.1), 0.12, 0.08), 0, 0.5); return finish(room(r, x, 1.4, 0.2, 2500), 0.9, drive=0.7)


def dragon_land(r, k):
    """Forty tons come down: the ground, the claws tearing turf, the wings slapping shut."""
    n = 2.6; t = seconds(n); x = 1.4 * np.sin(2 * np.pi * np.cumsum(30 + 24 * np.exp(-t * 12)) / SR) * hit(n, 0.004, 0.45)[:len(t)] + 0.9 * band(noise(r, n), 30, 220)[:len(t)] / 0.1 * 0.1 * hit(n, 0.006, 0.5)[:len(t)]
    for at, g in ((0, 1), (0.16, 0.7)): place(x, tight(THUMP.pick(r, 0.45, 0.6), 1.2, 0.6), at, g); place(x, tight(BODY.pick(r, 0.45, 0.6), 0.8, 0.4), at, 0.6)
    for _ in range(14): place(x, tight((MUD, TURF)[r.integers(2)].pick(r, 0.5, 0.8), 0.3, 0.15), r.uniform(0.02, 0.8), r.uniform(0.35, 0.8))
    place(x, tight(WING.nth(k, r, 0.6, 0.8), 1.0, 0.5), 0.25, 0.9); place(x, tight(CLOTH.pick(r, 0.45, 0.55), 0.8, 0.4), 0.4, 0.4); return finish(room(r, x[:len(t)], 1.2, 0.12, 2500), 0.95, drive=1.0, fade=0.4)


def dragon_step(r, k): n = 1.0; t = seconds(n); x = 0.9 * np.sin(2 * np.pi * np.cumsum(36 + 20 * np.exp(-t * 16)) / SR) * hit(n, 0.005, 0.2)[:len(t)]; place(x, tight(BODY.nth(k, r, 0.5, 0.65), 0.7, 0.3), 0, 0.9); place(x, tight(MUD.pick(r, 0.5, 0.7), 0.5, 0.2), 0.03, 0.9); place(x, tight(TURF.pick(r, 0.45, 0.6), 0.4, 0.2), 0.05, 0.8); return finish(x[:len(t)], 0.9, drive=0.7, fade=0.15)


def snap(r, k): return finish(room(r, lay(0.9, (tight(CHOP.nth(k, r, 0.45, 0.55), 0.35, 0.2), 0, 1), (tight(DOOR.pick(r, 0.7, 0.8), 0.4, 0.2), 0, 0.6), (tight(SPLINTER.pick(r, 0.6, 0.8), 0.3, 0.1), 0.004, 0.3)), 0.8, 0.12), 0.9, drive=0.8)


def bite(r, k):
    """Jaws close on mail and bone: a wet crunch with a growl behind it."""
    x = lay(1.8, (tight(CHOP.nth(k, r, 0.42, 0.52), 0.4, 0.2), 0, 0.8), (tight(BODY.pick(r, 0.5, 0.6), 0.6, 0.3), 0, 0.7), (tight(REPTILE.pick(r, 0.5, 0.65), 1.5, 0.6), 0, 0.4), (tight(CHAIN.pick(r, 0.7, 0.9), 0.5, 0.2), 0.03, 0.3))
    for j in range(5): place(x, tight(SPLINTER.pick(r, 0.4, 0.8), 0.4, 0.15), 0.02 + r.exponential(0.12), r.uniform(0.3, 0.7)); place(x, tight(SPLAT.pick(r, 0.6, 0.9), 0.35, 0.15), 0.03 + r.exponential(0.15), r.uniform(0.2, 0.45))
    return finish(room(r, x[:int(1.8 * SR)], 0.8, 0.1), 0.95, drive=0.9, fade=0.2)


def town_fire(r, length=30):
    """A whole town alight, heard from the field: roar and draught, with timber breaking in it."""
    n = length + 3; low = tile('249418', n, 0.6, 35, 2, r) + 0.8 * tile('234548', n, 0.7, 35, 2, r) + 0.6 * tile('395883', n, 0.5, 40, 1.5, r); low *= 0.6 + 0.6 * wander(r, n, 0.7, 0.4, 1)[:len(low)]; near = 0.35 * tile('418274', n, 0.75, 120, 1, r) + 0.3 * tile('394754', n, 0.7, 100, 1, r)
    breaks = scatter(r, [tight(CRACK.pick(r, 0.4, 0.8), 0.7, 0.3) for _ in range(8)] + [tight(PLANK.pick(r, 0.4, 0.6), 0.8, 0.4) for _ in range(6)], n + 2, 2.2, 1.5)[:len(low)]; return finish(loop(np.tanh(0.45 * (low + near + 0.9 * breaks / np.std(breaks) * 0.6)), 3), 0.85, fade=0)


def scatter(r, sounds, length, per_second, power):
    out = np.zeros(int((length + 5) * SR))
    for _ in range(int(per_second * length)): place(out, sounds[r.integers(len(sounds))], r.uniform(0, length), r.uniform(0.1, 1) ** power)
    return out[int(1.5 * SR):int((length - 0.5) * SR)]


def blows(r): return [f(r, k) for f in (clash, shield, armor) for k in range(8)] + [clash(r, k, True) for k in range(4)]


def crowd_far(r, length=30):
    """The roar of thousands: angry crowds slowed until they are deep, a wash of yells over them, and steel far off."""
    n = length + 2; mob = tile('316640', n, 0.8, 80, 1.5, r) + 0.8 * tile('316640', n, 0.68, 80, 1.5, r) + 0.7 * tile('130568', n, 0.72, 80, 2, r) + 0.5 * tile('82798', n, 0.7, 80, 1, r); mob = band(mob, 80, 2600, 1); mob *= wander(r, n, 0.4, 0.75, 1)[:len(mob)] / np.std(mob)
    voices = band(scatter(r, [speed(shout(rng(i), i), 0.95) for i in range(22)], n + 2, 26, 1.6), 120, 2200, 1)[:len(mob)]; steel = band(scatter(r, blows(rng(5)), n + 2, 45, 2), 150, 3200, 1)[:len(mob)]; low = band(noise(r, n), 38, 130)[:len(mob)]; low *= wander(r, n, 1.1, 0.4, 1)[:len(mob)] / np.std(low)
    return finish(loop(room(r, mob + 0.7 * voices / np.std(voices) + 0.45 * steel / np.std(steel) + 0.5 * low, 1.8, 0.5, 2500)[:len(mob)], 2), 0.8, fade=0)


def fight_near(r, k, length=22):
    n = length + 2; mob = tile('316640', n, (0.86, 0.92, 0.8)[k % 3], 100, 1.5, r); voices = scatter(r, [shout(rng(i + 40 * k), i) for i in range(14)] + [cry(rng(i + 40 * k), i) for i in range(6)] + [grunt(rng(i + 40 * k), i) for i in range(18)] * 2, n + 2, 7, 1.4)[:len(mob)]; steel = scatter(r, blows(rng(9 + k)), n + 2, 8, 1.7)[:len(mob)]
    return finish(loop(band(0.35 * mob + 0.9 * voices / np.std(voices) + 0.95 * steel / np.std(steel), 70, 9000, 1), 2), 0.85, fade=0)


def march(r, length=18):
    steps = [step(rng(i), i, g) for i in range(6) for g in ('mud', 'grass')]; links = [mail(rng(i), i) for i in range(8)]; out = np.zeros(int((length + 1) * SR)); men = [(r.uniform(0, 0.55), r.uniform(0.52, 0.58), r.uniform(0.2, 1)) for _ in range(40)]
    for off, beat, g in men:
        for j in range(int((length + 0.5) / beat)):
            at = off + j * beat + r.normal(0, 0.02) + 0.05; place(out, steps[r.integers(len(steps))], at, g)
            if r.random() < 0.4: place(out, links[r.integers(8)], at, 0.35 * g)
    return finish(loop(band(out, 50, 8000, 1), 1), 0.7, fade=0)


SHORT = {'clash': (clash, 8), 'clash_heavy': (lambda r, k: clash(r, k, True), 6), 'shield': (shield, 8), 'armor': (armor, 8), 'flesh': (flesh, 6), 'swing': (swing, 6), 'swing_heavy': (lambda r, k: swing(r, k, True), 4), 'fall': (fall, 6), 'mail': (mail, 8), 'bow': (bow, 6), 'arrow_by': (flyby, 6), 'arrow_wood': (arrow_wood, 6),
         'step_grass': (lambda r, k: step(r, k, 'grass'), 10), 'step_stone': (lambda r, k: step(r, k, 'stone'), 8), 'step_mud': (lambda r, k: step(r, k, 'mud'), 8), 'step_water': (lambda r, k: step(r, k, 'water'), 8), 'shout': (shout, 16), 'cry': (cry, 8), 'grunt': (grunt, 14),
         'bell': (bell, 3), 'collapse': (collapse, 5), 'ram': (ram, 5), 'hew': (hew, 6), 'ladder_up': (ladder_up, 3), 'ladder_down': (ladder_down, 3), 'rung': (rung, 6), 'stones': (stones, 4), 'drum': (drum, 3),
         'dragon_land': (dragon_land, 3), 'dragon_step': (dragon_step, 5), 'dragon_snap': (snap, 3), 'dragon_bite': (bite, 4)}
ONE = {'gate': gate, 'quench': quench}
LONG = {'crowd_far': crowd_far, 'fight_near_1': lambda r: fight_near(r, 0), 'fight_near_2': lambda r: fight_near(r, 1), 'fight_near_3': lambda r: fight_near(r, 2), 'march': march, 'burning': burning, 'river': river, 'ford': ford, 'meadow': meadow, 'bells': bells, 'town_fire': town_fire}
for w in VOICES: SHORT[f'roar_{w}'] = (functools.partial(roar, who=w), 3); SHORT[f'flap_{w}'] = (functools.partial(flap, who=w), 4); ONE[f'firestart_{w}'] = functools.partial(fire_start, k=list(VOICES).index(w), who=w); LONG[f'breath_{w}'] = functools.partial(breath, who=w)
