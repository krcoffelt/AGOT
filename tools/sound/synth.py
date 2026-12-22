"""Building blocks for the battle's sounds: noise, filters, struck-metal modes and envelopes. 48 kHz mono, floats."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000


def rng(seed): return np.random.default_rng(seed)
def seconds(n): return np.arange(int(n * SR)) / SR
def noise(r, length): return r.standard_normal(int(length * SR))


def band(x, low=None, high=None, order=2):
    if low and high: return sosfilt(butter(order, [low, min(high, SR * 0.49)], 'band', fs=SR, output='sos'), x)
    if low: return sosfilt(butter(order, low, 'high', fs=SR, output='sos'), x)
    return sosfilt(butter(order, min(high, SR * 0.49), 'low', fs=SR, output='sos'), x)


def hit(length, attack, decay):
    """Rises over `attack` seconds, then falls by 60 dB over `decay` seconds."""
    t = np.arange(int(round(length * SR, 6))) / SR
    return np.minimum(1, t / max(attack, 1e-5)) * 10 ** (-3 * np.maximum(0, t - attack) / decay)


def modes(r, length, freqs, decays, gains, spread=0.004):
    """A struck object: each resonance is a close pair of decaying sines, which gives metal its shimmer."""
    t = seconds(length); out = np.zeros_like(t)
    for f, d, g in zip(freqs, decays, gains):
        if f > SR * 0.45: continue
        for side in (-1, 1):
            out += g * 0.5 * np.sin(2 * np.pi * f * (1 + side * spread * r.random()) * t + r.random() * 6.28) * 10 ** (-3 * t / d)
    return out


def place(out, x, at, gain=1.0):
    i = int(at * SR); n = min(len(x), len(out) - i)
    if n > 0: out[i:i + n] += x[:n] * gain


def wander(r, length, rate, low=0.0, high=1.0):
    """A smooth random curve that takes a new value `rate` times a second."""
    n = int(length * rate) + 3; pts = r.uniform(low, high, n)
    return np.interp(seconds(length) * rate, np.arange(n), pts)


def room(r, x, decay=1.2, wet=0.15, high=5000):
    """The open strand: a short, dull tail with no early walls."""
    tail = band(noise(r, decay), 150, high) * 10 ** (-3 * seconds(decay) / decay)
    w = fftconvolve(x, tail / np.sqrt(np.sum(tail ** 2)))
    out = np.zeros(len(w)); out[:len(x)] = x
    return out + wet * w


def loop(x, fade=1.0):
    """Folds the end over the start at equal power, so that the sound repeats without a seam."""
    n = int(fade * SR); k = np.linspace(0, np.pi / 2, n); body = x[:-n].copy()
    body[:n] = body[:n] * np.sin(k) + x[-n:] * np.cos(k)
    return body


def finish(x, peak=0.9, drive=0.0, fade=0.01):
    x = band(x, 25)
    if drive: x = np.tanh(x / np.max(np.abs(x)) * (1 + drive))
    if fade: n = int(fade * SR); x[-n:] *= np.linspace(1, 0, n)
    return x / np.max(np.abs(x)) * peak
