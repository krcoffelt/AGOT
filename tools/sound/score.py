"""The score: an original theme in D minor at 96 beats a minute, played on the CC0 Versilian sample libraries.

Three stems of the same 24 bars (60 s) run in step, and the game fades them with the fighting: 'calm', 'battle', 'peak'.
Notes are written as (MIDI note, start beat, beats, loudness). Tails wrap round, so each stem loops without a seam.
"""
import glob, os, re
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from scipy.interpolate import CubicSpline
from synth import SR, band, rng

LIB = os.environ.get('STRAND_SAMPLES', '/home/user/sgossner')
VSCO, VCSL = LIB + '/vsco-2-ce/', LIB + '/vcsl/'
BEAT = 60 / 96; BARS = 24; N = int(BARS * 4 * BEAT * SR)
NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def load(path):
    x, rate = sf.read(path); x = x if x.ndim == 2 else np.stack([x, x], 1); loud = np.max(np.abs(x), 1); start = np.argmax(loud > 0.02 * loud.max())
    return x[max(0, start - 200):], rate


def pitch(x, rate, near):
    """The sounding pitch, looked for in the octaves round the name, because libraries number octaves differently."""
    y = x[int(0.25 * rate):int(0.25 * rate) + 32768].mean(1); S = np.abs(np.fft.rfft(y * np.hanning(len(y)), 1 << 18)); best = None
    for octave in (-12, 0, 12, 24):
        for cents in np.arange(-60, 61, 6):
            f = 440 * 2 ** ((near + octave + cents / 100 - 69) / 12)
            if f > 2500: continue      # no instrument here is written so high
            k = np.round(np.arange(1, 9) * f / rate * (1 << 18)).astype(int); odd = np.round((np.arange(1, 9) - 0.5) * f / rate * (1 << 18)).astype(int)
            s = np.sum(np.log(S[k] + 1e-3 * S.max())) - np.sum(np.log(S[odd] + 1e-3 * S.max()))
            if best is None or s > best[0]: best = (s, near + octave + cents / 100)
    return best[1]


class Instrument:
    def __init__(self, pattern, gain=1.0, release=0.35, octave=None):
        files = sorted(glob.glob(VSCO + glob.escape(os.path.dirname(pattern)) + '/' + os.path.basename(pattern))); self.gain, self.release, self.notes = gain, release, []
        if not files: raise FileNotFoundError(pattern)
        for f in files:
            m = re.search(r'_([A-G])(#?)(\d)_', os.path.basename(f)); x, rate = load(f); name = 12 * (int(m[3]) + 1) + NAMES[m[1]] + bool(m[2]); self.notes.append([name, x / np.sqrt(np.mean(x[:rate] ** 2)) * 0.1, rate, x])
        if octave is None: octave = int(np.median([round((pitch(q[3], q[2], q[0]) - q[0]) / 12) for q in self.notes])) * 12
        self.octave = octave
        for q in self.notes: q[0] += octave; q[3] = None

    def play(self, out, note, beat, beats, loud, late=0.0):
        same = sorted(self.notes, key=lambda q: abs(q[0] - note)); same = [q for q in same if q[0] == same[0][0]]; q = same[int(beat * 2) % len(same)]; step = 2 ** ((note - q[0]) / 12) * q[2] / SR; n = min(int((beats * BEAT + self.release) * SR), int(len(q[1]) / step) - 2)
        a = int(n * step) + 4; y = CubicSpline(np.arange(a), q[1][:a])(np.arange(n) * step); r = min(n, int(self.release * SR)); y[-r:] *= np.linspace(1, 0, r)[:, None] ** 1.5
        add(out, y * loud * self.gain, beat * BEAT + late)


def add(out, y, at):
    i = np.arange(len(y)) + int(at * SR); np.add.at(out, i % len(out), y) if len(y) > len(out) else out.__setitem__(i % len(out), out[i % len(out)] + y)


def drum(pattern, gain=1.0):
    files = sorted(glob.glob(VCSL + glob.escape(os.path.dirname(pattern)) + '/' + os.path.basename(pattern))); assert files, pattern; hits = []
    for f in files: x, rate = load(f); k = np.arange(int(len(x) * SR / rate) - 2) * rate / SR; y = np.stack([np.interp(k, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1); hits.append(y / np.max(np.abs(y)) * gain)
    return hits


def hall(x, seed, decay=2.6, wet=0.28):
    """A large, dark hall, applied in a circle so that the tail of the last bar rings into the first."""
    r = rng(seed); n = int(decay * SR); ir = np.stack([band(r.standard_normal(n), 120, 4200) for _ in range(2)], 1) * (10 ** (-3 * np.arange(n) / n))[:, None]; ir /= np.sqrt(np.sum(ir ** 2, 0)); m = len(x)
    if m < n: raise ValueError('shorter than the hall')
    return x + wet * np.fft.irfft(np.fft.rfft(x, axis=0) * np.fft.rfft(ir, m, axis=0), m, axis=0)


# two bars each: Dm Dm Bb C | Dm F Gm A | Bb C Dm Dm
CHORDS = [(38, 53, 57, 62), (38, 57, 62, 65), (34, 53, 58, 62), (36, 55, 60, 64), (38, 53, 57, 62), (41, 53, 57, 60), (43, 55, 58, 62), (45, 52, 57, 61), (34, 53, 58, 62), (36, 55, 60, 64), (38, 53, 57, 62), (38, 50, 57, 62)]
THEME = [(62, 0, 3), (64, 3, 1), (69, 4, 4), (67, 8, 2), (65, 10, 1), (64, 11, 1), (62, 12, 4), (65, 16, 3), (67, 19, 1), (62, 20, 4), (64, 24, 2), (67, 26, 2), (64, 28, 4), (62, 32, 3), (64, 35, 1), (69, 36, 4), (72, 40, 3), (70, 43, 1), (69, 44, 4),
         (70, 48, 2), (69, 50, 1), (67, 51, 1), (67, 52, 4), (69, 56, 2), (67, 58, 1), (64, 59, 1), (61, 60, 4), (62, 64, 2), (65, 66, 2), (70, 68, 4), (72, 72, 2), (70, 74, 1), (67, 75, 1), (64, 76, 4), (65, 80, 2), (64, 82, 2), (62, 84, 8)]


class Band:
    def __init__(self):
        jobs = {'cello': ('Strings/Cello Section/susvib/susvib_*_v3_1.wav', 1.0, 0.5), 'cello_soft': ('Strings/Cello Section/susvib/susvib_*_v1_1.wav', 1.0, 0.7), 'spic': ('Strings/Cello Section/spic/spic_*_v2_*.wav', 1.0, 0.15), 'bass': ('Strings/Solo Contrabass/SusVib/*_v3_rr1.wav', 1.0, 0.6),
                'viola': ('Strings/Viola Section/susvib/*_v1_1.wav', 1.0, 0.7), 'violin': ('Strings/Violin Section/susVib/*_v2.wav', 1.0, 0.5), 'horn': ('Brass/F Horn/sus/*_v3_1.wav', 1.0, 0.4), 'horn_soft': ('Brass/F Horn/sus/*_v1_1.wav', 1.0, 0.6), 'tuba': ('Brass/Tuba/sus/*_v2_rr1_Mid.wav', 1.0, 0.4), 'trombone': ('Brass/Tenor Trombone/sus/*_v2_1.wav', 1.0, 0.4), 'harp': ('Strings/Harp/*.wav', 1.0, 1.5)}
        with ThreadPoolExecutor(4) as pool: self.i = dict(zip(jobs, pool.map(lambda j: Instrument(*j), jobs.values())))
        S = 'Membranophones/Struck Membranophones/'; self.big = drum(S + 'Bass Drum 1/*_v7_*.wav'); self.mid = drum(S + 'Frame Drum/HDrumL_Hit_v3_*.wav'); self.small = drum(S + 'Frame Drum/HDrumS_Hit_v3_*.wav'); self.tick = drum(S + 'Frame Drum/HDrumS_HitMuted_v3_*.wav')
        self.timp = {k: drum(S + f'Timpani 1/Hit/Timpani{k}_Hit_v4_*.wav') for k in range(1, 6)}; self.gong = drum('Idiophones/Struck Idiophones/Gong 1/gong_f.wav')

    def calm(self, theme=0.55):
        out = np.zeros((N, 2)); I = self.i
        for b, (root, *up) in enumerate(CHORDS):
            I['bass'].play(out, root - 12 if root > 40 else root, b * 8, 8, 0.55); I['cello_soft'].play(out, root + 12 if root < 40 else root, b * 8, 8, 0.45, 0.03)
            for k, n in enumerate(up): I['viola'].play(out, n, b * 8, 8, 0.24, 0.02 * k)
            for k, n in enumerate((root + 12, *up, *reversed(up[:2]), root + 12)): I['harp'].play(out, n, b * 8 + k, 1, 0.16, 0.01)
        for n, at, d in THEME: I['horn_soft'].play(out, n, at, d, theme * 0.6)
        return hall(out, 1, 3.2, 0.4)

    def battle(self):
        out = np.zeros((N, 2)); I, r = self.i, rng(7)
        for b, (root, *up) in enumerate(CHORDS):
            I['bass'].play(out, root, b * 8, 7.8, 0.7)
            for e in range(16): n = root + (0, 0, 12, 0, 7, 0, 12, 10)[e % 8] if e % 8 < 7 else root + 12; I['spic'].play(out, n, b * 8 + e / 2, 0.5, 0.62 if e % 4 == 0 else 0.4, r.uniform(0, 0.008))
        for bar in range(BARS):
            for at, kit, g in ((0, self.big, 0.55), (1.5, self.mid, 0.35), (2, self.big, 0.35), (3, self.mid, 0.38), (3.5, self.mid, 0.24)): add(out, kit[r.integers(len(kit))] * g * r.uniform(0.85, 1), (bar * 4 + at) * BEAT + r.uniform(0, 0.008))
            for q in range(8): add(out, self.tick[r.integers(len(self.tick))] * (0.13 if q % 2 else 0.07), (bar * 4 + q / 2 + 0.0) * BEAT + r.uniform(0, 0.01))
            if bar % 4 == 3:
                for q in range(6): add(out, self.small[r.integers(len(self.small))] * (0.12 + 0.05 * q), (bar * 4 + 2.5 + q / 4) * BEAT)
        return hall(out, 2, 2.2, 0.22)

    def peak(self):
        out = np.zeros((N, 2)); I, r = self.i, rng(8)
        for n, at, d in THEME: I['horn'].play(out, n, at, d, 0.75); I['trombone'].play(out, n - 12, at, d, 0.45, 0.01); I['violin'].play(out, n + 12, at, d, 0.32, 0.015)
        for b, (root, *up) in enumerate(CHORDS):
            for h in range(2): I['tuba'].play(out, root, b * 8 + h * 4, 3.8, 0.5)
            for n in up: I['cello'].play(out, n, b * 8, 8, 0.22)
            t = self.timp[2 if root in (38, 43) else 3 if root in (36, 45) else 1]
            for at, g in ((0, 0.6), (3.5, 0.3), (4, 0.5), (7, 0.3), (7.5, 0.4)): add(out, t[r.integers(len(t))] * g, (b * 8 + at) * BEAT)
        for at in (0, 32, 64): add(out, self.gong[0] * 0.22, at * BEAT)
        return hall(out, 3, 2.6, 0.3)

    def ending(self, won):
        """Ten seconds to close on: up to D major for a win, down to an open fifth for a loss."""
        out = np.zeros((int(13 * SR), 2)); I = self.i; line = [(62, 0, 2), (64, 2, 1), (69, 3, 1), (74, 4, 7)] if won else [(65, 0, 2), (64, 2, 2), (62, 4, 2), (57, 6, 6)]; hold = (38, 50, 57, 62, 66) if won else (38, 45, 50, 57)
        for n, at, d in line: I['horn' if won else 'horn_soft'].play(out, n, at, d, 0.7); I['violin' if won else 'cello_soft'].play(out, n + 12 if won else n - 12, at, d, 0.4)
        for n in (34, 53, 58) if won else (43, 55, 58): I['cello'].play(out, n, 0, 3.8, 0.3)
        for n in hold: I['cello' if n > 40 else 'bass'].play(out, n, 4, 8 if not won else 7, 0.35)
        add(out, self.big[0] * 0.6, 4 * BEAT); add(out, self.gong[0] * (0.4 if won else 0.2), 4 * BEAT); y = hall(out, 4, 3.0, 0.35); y[-SR * 2:] *= np.linspace(1, 0, SR * 2)[:, None]; return y
