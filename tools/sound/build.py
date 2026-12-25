"""Makes every sound and piece of music for the battle: python3 tools/sound/build.py (needs numpy, scipy, soundfile).

The instruments and struck steel come from two CC0 libraries. Clone them into one folder and name it in STRAND_SAMPLES:
    https://github.com/sgossner/VSCO-2-CE    https://github.com/sgossner/VCSL
Short sounds are written as FLAC, long loops and music as Ogg Vorbis, to unreal/Strand/Art/Sound.
"""
import os, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score, scorpions, weapons, world
from synth import SR, rng

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'unreal', 'Strand', 'Art', 'Sound')


def seed(name): return rng(zlib.crc32(name.encode()))


def save(name, x, long=False):
    if not np.isfinite(x).all(): raise ValueError(f'{name} is broken')
    path = os.path.join(OUT, name + ('.ogg' if long else '.flac')); x = np.clip(x, -1, 1).astype('float32')
    if not long: sf.write(path, x, SR, subtype='PCM_16'); return name
    with sf.SoundFile(path, 'w', SR, 1 if x.ndim == 1 else 2, format='OGG', subtype='VORBIS') as f:      # in pieces: libsndfile's Vorbis writer overflows its stack on one long write
        for i in range(0, len(x), SR): f.write(x[i:i + SR])
    return name


SHORT = {**weapons.SOUNDS, **scorpions.SOUNDS}


def shorts(name):
    make, count = SHORT[name]; return [save(f'{name}_{i + 1}', make(seed(f'{name}{i}'))) for i in range(count)]


def bank(): return [world.shout(seed(f'shout{i}')) for i in range(60)]


def big(name):
    r = seed(name)
    if name == 'voices': b = bank(); return [save(f'shout_{i + 1}', b[i]) for i in range(16)]
    if name == 'crowd_far': return save(name, world.crowd_far(r, bank()), True)
    if name.startswith('fight_near'): return save(name, world.fight_near(r, bank(), [f(rng(900 + k)) for f in (weapons.clash, weapons.shield, weapons.armor) for k in range(8)]), True)
    if name == 'march': return save(name, world.march(r, [weapons.step(rng(k), g) for k in range(8) for g in ('mud', 'sand')]), True)
    if name.startswith('music_'):
        part = name[6:]; b = score.Band(); x = b.ending(part == 'won') if part in ('won', 'lost') else getattr(b, part)(); return save(name, x * MUSIC, True)
    kind, _, who = name.partition('_'); old = who.startswith('rust')
    if kind in ('roar', 'flap', 'firestart'): return save(name, {'roar': world.roar, 'flap': world.flap, 'firestart': world.fire_start}[kind](r, old))
    if kind == 'breath': return save(name, world.breath(r, old), True)
    if kind == 'horn': return save(name, world.horn(r, who == 'levy'))
    return save(name, getattr(world, name)(r), True)


MUSIC = 0.6      # one gain for every stem, so that their balance is the one in the score
BIG = ['music_calm', 'music_battle', 'music_peak', 'music_won', 'music_lost', 'crowd_far', 'fight_near_1', 'fight_near_2', 'fight_near_3', 'march', 'voices', 'burning', 'wind', 'surf', 'lapping', 'horn_wardens', 'horn_levy', 'breath_pale', 'breath_rust', 'firestart_pale', 'firestart_rust'] \
    + [f'{k}_{d}_{i}' for k, n in (('roar', 3), ('flap', 4)) for d in ('pale', 'rust') for i in range(1, n + 1)]

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(big, n) for n in BIG] + [pool.submit(shorts, n) for n in SHORT]
        for j in jobs: j.result()
    files = os.listdir(OUT); print(len(files), 'files,', sum(os.path.getsize(os.path.join(OUT, f)) for f in files) // 1024, 'KB')
