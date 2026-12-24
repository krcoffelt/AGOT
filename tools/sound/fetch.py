"""Downloads the recordings that recorded.py uses: python3 tools/sound/fetch.py <folder>, then set STRAND_RECORDINGS to that folder.

They are CC0 clips from Freesound, kept in the FSD50K collection on Zenodo. The archive is 30 GB in parts, so single clips are read out of it by byte range.
"""
import csv, json, os, struct, sys, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor

BASE = 'https://zenodo.org/api/records/4060432/files/FSD50K.'; PART = 3221225472; HERE = os.path.dirname(os.path.abspath(__file__))


def read(name, first, last):
    for wait in (1, 3, 9, 27):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{BASE}{name}/content', headers={'Range': f'bytes={first}-{last}'}), timeout=90) as f: data = f.read(); size = int(f.headers['Content-Range'].split('/')[1])
            if len(data) == last - first + 1: return data, size
        except OSError: pass
        time.sleep(wait)
    raise OSError(f'could not read {name}')


def index(part):
    """Where each clip starts: the archive's own table of contents, which is at its end."""
    last = f'{part}_audio.zip'; size = read(last, 0, 0)[1]; tail = read(last, size - 70000, size - 1)[0]; q = tail.rfind(b'PK\6\6')
    if q >= 0: disk, where, _, _, length, start = struct.unpack('<IIQQQQ', tail[q + 16:q + 56])
    else: e = tail.rfind(b'PK\5\6'); disk, where, _, _, length, start = struct.unpack('<HHHHII', tail[e + 4:e + 20])
    name = lambda d: last if d == disk else f'{part}_audio.z{d + 1:02d}'; table = b''
    while len(table) < length: end = min(size if where == disk else PART, start + length - len(table)) - 1; table += read(name(where), start, end)[0]; where += 1; start = 0
    found, p = {}, 0
    while table[p:p + 4] == b'PK\1\2':
        packed, full, n, x, c, d = struct.unpack('<IIHHHH', table[p + 20:p + 36]); at, = struct.unpack('<I', table[p + 42:p + 46]); extra = table[p + 46 + n:p + 46 + n + x]; i = 0
        while i + 4 <= len(extra):
            kind, w = struct.unpack('<HH', extra[i:i + 4])
            if kind == 1:
                v = list(struct.unpack(f'<{w // 8}Q', extra[i + 4:i + 4 + w // 8 * 8]))
                if full == 0xffffffff: v.pop(0)
                if packed == 0xffffffff: packed = v.pop(0)
                if at == 0xffffffff: at = v.pop(0)
            i += 4 + w
        found[os.path.basename(table[p + 46:p + 46 + n].decode())] = (d, at, packed, n); p += 46 + n + x + c
    return found, disk, size, name


def main(folder):
    os.makedirs(folder, exist_ok=True); want = list(csv.DictReader(open(os.path.join(HERE, 'recordings.csv')))); tables = {p: index(p) for p in {w['part'] for w in want}}

    def one(w):
        path = os.path.join(folder, w['id'] + '.wav')
        if os.path.exists(path): return
        found, disk, size, name = tables[w['part']]; d, at, packed, n = found[w['id'] + '.wav']; need = 30 + n + 64 + packed; data = b''
        while len(data) < need and d <= disk: end = min(size if d == disk else PART, at + need - len(data)) - 1; data += read(name(d), at, end)[0]; d += 1; at = 0
        a, b = struct.unpack('<HH', data[26:30]); raw = data[30 + a + b:30 + a + b + packed]; raw = zlib.decompress(raw, -15) if data[8] == 8 else raw
        with open(path, 'wb') as f: f.write(raw)

    with ThreadPoolExecutor(6) as pool: list(pool.map(one, want))
    print(len(want), 'recordings in', folder)


if __name__ == '__main__': main(sys.argv[1])
