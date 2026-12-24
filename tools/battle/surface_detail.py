"""Build seamless material data for the Unreal shaders. Requires NumPy only."""
from pathlib import Path
import struct
import zlib

import numpy as np

SIZE = 1024
OUT = Path(__file__).resolve().parents[2] / 'unreal/Strand/Art/Textures/T_SurfaceDetail.png'


def tile():
    rng = np.random.default_rng(8396)
    y, x = np.mgrid[:SIZE, :SIZE].astype('f') / SIZE

    def noise(cols, rows=None):
        rows = rows or cols
        lut = rng.standard_normal((rows, cols), dtype=np.float32)
        u, v = x*cols, y*rows
        i, j = u.astype('i'), v.astype('i')
        du, dv = (u-i).astype('f'), (v-j).astype('f')
        du, dv = du*du*(3-2*du), dv*dv*(3-2*dv)
        a = lut[j, i]*(1-du) + lut[j, (i+1)%cols]*du
        b = lut[(j+1)%rows, i]*(1-du) + lut[(j+1)%rows, (i+1)%cols]*du
        return a*(1-dv)+b*dv

    # Red is a pitted height field, green the depth of fine scores,
    # blue the streaks of a draw file or a piece of split oak.
    pits = np.clip((noise(225)+.45*noise(47)-1.38)*.88, 0, 1)
    relief = .53 + .083*noise(13) + .089*noise(42) + .079*noise(122) + .076*noise(384) - .36*pits
    cuts = np.zeros_like(relief)
    for _ in range(2200):
        length = int(rng.uniform(8, 117))
        cx, cy = rng.integers(SIZE, size=2)
        angle = rng.normal(.29, .28) if rng.random() < .65 else rng.uniform(0, np.pi)
        t = np.arange(2*length, dtype='f')*.5
        width = rng.uniform(.42, 1.65)
        depth = rng.uniform(.22, 1)*np.sin(t*np.pi/length)**.48
        arc = np.sin(t*np.pi/length)*rng.normal(0, 1.45)
        for offset in (-1, 0, 1):
            u = cx + np.cos(angle)*t - np.sin(angle)*(arc+offset)
            v = cy + np.sin(angle)*t + np.cos(angle)*(arc+offset)
            np.maximum.at(cuts, (np.rint(v).astype('i')%SIZE, np.rint(u).astype('i')%SIZE),
                          depth*np.exp(-(offset/width)**2))
    fibres = .5 + .14*noise(376, 10) + .092*noise(171, 6) + .068*noise(512, 49)
    return np.clip(np.stack([relief, cuts, fibres], axis=2)*255+.5, 0, 255).astype('uint8')


def chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag+data))


if __name__ == '__main__':
    header = struct.pack('>2I5B', SIZE, SIZE, 8, 2, 0, 0, 0)
    rows = b''.join(b'\0'+row.tobytes() for row in tile())
    OUT.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
                    + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
