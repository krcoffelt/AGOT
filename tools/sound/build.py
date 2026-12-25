"""Makes every sound and piece of music for the battle: python3 tools/sound/build.py (needs numpy, scipy, soundfile).

It works from CC0 material that is not in this repository. Fetch it first:
    python3 tools/sound/fetch.py <folder>, and name the folder in STRAND_RECORDINGS
    clone https://github.com/sgossner/VSCO-2-CE as vsco-2-ce and https://github.com/sgossner/VCSL as vcsl into one folder, and name it in STRAND_SAMPLES
Short sounds are written as FLAC, long loops and music as Ogg Vorbis, to unreal/Strand/Art/Sound, with SOURCES.md.
"""
import csv, os, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horses, recorded, score, scorpions, world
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


def make(name):
    """All the files of one sound, and the recordings that went into them."""
    r = seed(name); recorded.USED.clear()
    if name in recorded.SHORT: f, count = recorded.SHORT[name]; [save(f'{name}_{i + 1}', f(seed(f'{name}{i}'), i)) for i in range(count)]
    elif name in MORE: f, count = MORE[name]; [save(f'{name}_{i + 1}', f(seed(f'{name}{i}'))) for i in range(count)]
    elif name == 'horse_neigh': [save(f'{name}_{i + 1}', horses.neigh(i)(seed(f'neigh{i}'))) for i in range(len(horses.NEIGH))]
    elif name in recorded.ONE: save(name, recorded.ONE[name](r))
    elif name in recorded.LONG: save(name, recorded.LONG[name](r), True)
    elif name == 'arrow_ground': [save(f'{name}_{i + 1}', world.stick(seed(f'{name}{i}'))) for i in range(5)]
    elif name.startswith('music_'): part = name[6:]; b = score.Band(); save(name, (b.ending(part == 'won') if part in ('won', 'lost') else getattr(b, part)()) * MUSIC, True)
    elif name.startswith('horn_'): save(name, world.horn(r, name[5:]))
    else: save(name, getattr(world, name)(r), True)
    return name, sorted(recorded.USED)


def sources(made):
    """Writes down where every sound came from."""
    here = os.path.dirname(os.path.abspath(__file__)); about = {q['id']: q for q in csv.DictReader(open(os.path.join(here, 'recordings.csv')))}; by = {}
    for name, ids in made:
        for i in ids: by.setdefault(i, []).append(name)
    lines = ['# Where the sounds come from', '', 'Made by `tools/sound/build.py`, which also writes this file. Nothing was bought, and no sound or music comes from any film, series or game.', '',
             '- **Music** (`music_*`): our own score, `tools/sound/score.py`, played on [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE) (strings, harp, brass) and [VCSL](https://github.com/sgossner/VCSL) (drums, timpani, gong) by Versilian Studios. Both are CC0 1.0.',
             '- **Horns, wind, shallow water, arrows in the ground, the scorpions** (' + ', '.join(f'`{n}`' for n, ids in made if not ids and not n.startswith('music')) + '): synthesized by us.', '- **Spoken lines** (`vo_*`): synthetic voices, made by `tools/battle/tumbleton.py` with Kokoro ONNX v1.0. Not made by this script.', '- **Everything else**: edited and layered by us from the recordings below, some with a synthesized layer. All are CC0 1.0 (public domain) on Freesound, by way of the FSD50K collection. CC0 asks for no credit; thank you all the same.', '', '| Recording | By | Used in |', '| --- | --- | --- |']
    lines += [f"| [{about[i]['title'].replace('|', '/')}](https://freesound.org/s/{i}/) | {about[i]['by']} | {', '.join(sorted(n))} |" for i, n in sorted(by.items(), key=lambda q: int(q[0]))]
    with open(os.path.join(OUT, 'SOURCES.md'), 'w') as f: f.write('\n'.join(lines) + '\n')


MORE = {**scorpions.SOUNDS, **horses.SOUNDS}; MUSIC = 0.6      # one gain for every stem, so that their balance is the one in the score
NAMES = ['music_calm', 'music_battle', 'music_peak', 'music_won', 'music_lost', *recorded.LONG, *recorded.ONE, *recorded.SHORT, 'arrow_ground', 'wind', 'wading', 'horn_blacks', 'horn_greens', 'horn_wolves', *MORE, 'horse_neigh']

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):      # the spoken lines (vo_*) are made elsewhere, by tools/battle/tumbleton.py
        if f.endswith(('.flac', '.ogg')) and not f.startswith('vo_'): os.remove(os.path.join(OUT, f))
    with ProcessPoolExecutor(4) as pool: made = list(pool.map(make, NAMES))
    sources(made); files = [f for f in os.listdir(OUT) if not f.startswith('vo_')]; print(len(files), 'files,', sum(os.path.getsize(os.path.join(OUT, f)) for f in files) // 1024, 'KB')
