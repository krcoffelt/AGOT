"""The scorpions on the castle: winding, aiming, loosing, and what their bolts do. All made from noise and tones.

    python3 tools/sound/scorpions.py        writes only these (build.py writes them with everything else)
"""
import numpy as np
from synth import SR, band, finish, hit, modes, noise, place, seconds, wander


def pawl(r):
    """One tooth of the windlass: an iron pawl drops on its ratchet, and the wooden drum answers."""
    f = r.uniform(1500, 1900); out = modes(r, 0.32, f * np.array([1, 1.63, 2.41, 3.77]), [0.07, 0.05, 0.035, 0.02], [1, 0.8, 0.6, 0.3], 0.012)
    place(out, band(noise(r, 0.02), 1800, 9000) * hit(0.02, 0.0003, 0.012), 0, 1.4); place(out, modes(r, 0.3, r.uniform(150, 180) * np.array([1, 2.2, 3.4]), [0.12, 0.07, 0.04], [1, 0.5, 0.3], 0.02), 0.002, 1.5)
    place(out, band(noise(r, 0.12), 300, 1400) * hit(0.12, 0.03, 0.09), 0.03, 0.12); return finish(out, 0.7)


def groan(r, length, low, high, rate):
    """Timber and rope taking a load: a train of slips that follow each other faster as the pitch climbs."""
    out = np.zeros(int(length * SR)); t = 0.0
    while t < length - 0.08:
        k = t / length; f = low + (high - low) * k; q = band(noise(r, 0.05), f * 0.8, f * 1.5) * hit(0.05, 0.001, 0.03) + modes(r, 0.05, [f, f * 1.51, f * 2.3], [0.03, 0.02, 0.012], [1, 0.6, 0.3], 0.03) * 0.5
        place(out, q, t, r.uniform(0.4, 1) * (0.4 + 0.6 * np.sin(np.pi * min(1, k * 1.15)))); t += 1 / (rate * (0.6 + 1.1 * k) * r.uniform(0.7, 1.4))
    return out


def aim(r):
    """The bow swings on its iron pivot to find its mark."""
    out = groan(r, 1.7, 190, 330, 34); place(out, groan(r, 1.5, 420, 640, 22), 0.1, 0.5); return finish(out * wander(r, 1.7, 5, 0.5, 1.0)[:len(out)], 0.6, fade=0.15)


def lock(r):
    """The warning: the pivot is pinned with two hard iron knocks, a third of a second before the bolt."""
    out = np.zeros(int(0.9 * SR))
    for at, f, g in ((0, 640, 1), (0.10, 880, 0.85)):
        place(out, modes(r, 0.7, f * np.array([1, 2.76, 5.4, 8.9]) * r.uniform(0.98, 1.02), [0.42, 0.25, 0.12, 0.06], [1, 0.7, 0.45, 0.2], 0.003), at, g); place(out, band(noise(r, 0.03), 1200, 8000) * hit(0.03, 0.0003, 0.02), at, 1.2 * g)
        place(out, modes(r, 0.3, [130, 290], [0.12, 0.07], [1, 0.5], 0.02), at, 0.9 * g)
    return finish(out, 0.9)


def loose(r):
    """Four metres of bow let go: a crack, the limbs' thump, the string shivering, and the frame jumping on its sleepers."""
    n = 1.8; t = seconds(n); f = r.uniform(41, 47); out = 1.3 * np.sin(2 * np.pi * (f * t + 26 * (1 - np.exp(-t / 0.03)) * 0.03)) * 10 ** (-3 * t / 0.55)
    out += modes(r, n, f * 2 * np.array([1, 2.02, 3.05, 4.1, 5.2, 6.3]), [0.7, 0.55, 0.4, 0.3, 0.22, 0.16], [1.5, 1.5, 1.2, 0.9, 0.6, 0.4], 0.012) * (1 + 0.5 * np.sin(2 * np.pi * 23 * t))
    place(out, band(noise(r, 0.06), 700, 7000) * hit(0.06, 0.0004, 0.03), 0, 4.0); place(out, band(noise(r, 0.35), 90, 620) * hit(0.35, 0.002, 0.2), 0.004, 2.6)
    place(out, band(noise(r, 0.5), 1200, 4200) * hit(0.5, 0.02, 0.3), 0.01, 0.8)      # the bolt leaves its groove
    for at, g in ((0.09, 1), (0.21, 0.5), (0.30, 0.25)): place(out, modes(r, 0.3, r.uniform(105, 130) * np.array([1, 2.3, 3.9]), [0.14, 0.08, 0.05], [1, 0.6, 0.3], 0.02), at, 0.9 * g); place(out, band(noise(r, 0.05), 900, 5000) * hit(0.05, 0.001, 0.03), at, 0.35 * g)
    return finish(out, 0.95, drive=0.8, fade=0.2)


def past(r):
    """Four metres of ash going by at a hundred metres a second: a tearing hum that drops as it passes, a third of a second in."""
    n = 1.1; x = noise(r, n); t = seconds(n) - 0.35; near = 1 / (1 + (t / np.where(t < 0, 0.075, 0.13)) ** 2); k = 1 / (1 + np.exp(t / 0.025))
    out = (band(x, 500, 2600) * k + band(x, 260, 1500) * (1 - k)) * near * (1 + 0.7 * np.sin(2 * np.pi * r.uniform(34, 42) * seconds(n)))
    phase = 2 * np.pi * np.cumsum(118 * k + 84 * (1 - k)) / SR; out += 0.5 * (np.sin(phase) + 0.5 * np.sin(2 * phase + 1)) * near; return finish(out, 0.9, drive=0.5, fade=0.15)


def strike(r):
    """An iron head through scale and into flesh."""
    out = np.zeros(int(0.9 * SR)); place(out, band(noise(r, 0.3), 40, 260) * hit(0.3, 0.001, 0.2), 0, 5); place(out, band(noise(r, 0.12), 350, 3000) * hit(0.12, 0.0005, 0.06), 0, 1.6)
    for i in range(7): place(out, modes(r, 0.12, r.uniform(700, 2600) * np.array([1, 1.9]), [0.05, 0.03], [1, 0.5], 0.02), r.uniform(0, 0.09), r.uniform(0.2, 0.6))      # scales break
    place(out, band(noise(r, 0.3), 250, 900) * wander(r, 0.3, 60) * hit(0.3, 0.02, 0.2), 0.05, 1.2); place(out, modes(r, 0.5, r.uniform(70, 85) * np.array([1, 2.4, 4.1]), [0.3, 0.15, 0.08], [1, 0.5, 0.3], 0.02), 0.01, 1.2); return finish(out, 0.95, drive=0.7)


def earth(r):
    """A bolt that missed, buried to a third in the ground and humming."""
    out = np.zeros(int(1.1 * SR)); place(out, band(noise(r, 0.35), 35, 300) * hit(0.35, 0.001, 0.22), 0, 5); place(out, band(noise(r, 0.5), 500, 3500) * hit(0.5, 0.005, 0.35), 0.01, 0.6)
    f = r.uniform(52, 64); place(out, modes(r, 1.0, f * np.array([1, 2.7, 5.3]), [0.6, 0.3, 0.15], [1, 0.6, 0.3], 0.01), 0.01, 0.8)
    for i in range(12): place(out, band(noise(r, 0.03), 400, 2500) * hit(0.03, 0.001, 0.02), r.uniform(0.15, 0.7), r.uniform(0.05, 0.3))      # clods come down
    return finish(out, 0.9, drive=0.5)


def ruin(r):
    """The string burns through, one limb splits and the great beam falls into the fork."""
    out = np.zeros(int(3.0 * SR)); place(out, loose(r), 0, 0.7); place(out, groan(r, 0.7, 240, 520, 60), 0.05, 1.2)
    for at, g in ((0.12, 1), (0.34, 0.7), (0.72, 1.2), (0.95, 0.6), (1.3, 0.35)):
        place(out, band(noise(r, 0.05), 900, 9000) * hit(0.05, 0.0003, 0.02), at, 1.6 * g); place(out, modes(r, 0.4, r.uniform(120, 260) * np.array([1, 1.7, 2.9, 4.4]), [0.2, 0.12, 0.07, 0.04], [1, 0.8, 0.5, 0.3], 0.03), at, 1.4 * g); place(out, band(noise(r, 0.4), 40, 240) * hit(0.4, 0.003, 0.25), at, 2.4 * g)
    for i in range(70): place(out, band(noise(r, 0.012), 1500, 9000) * hit(0.012, 0.0003, 0.007), 0.3 + 2.5 * r.random() ** 1.6, r.uniform(0.1, 0.6))      # it goes on crackling
    return finish(out, 0.95, drive=0.6, fade=0.5)


SOUNDS = {'scorpion_pawl': (pawl, 6), 'scorpion_aim': (aim, 3), 'scorpion_lock': (lock, 2), 'scorpion_loose': (loose, 4), 'bolt_past': (past, 4), 'bolt_strike': (strike, 3), 'bolt_earth': (earth, 4), 'scorpion_ruin': (ruin, 2)}

if __name__ == '__main__':
    import build
    for name in SOUNDS: print(name, len(build.shorts(name)))
