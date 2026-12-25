"""Look at a mounted soldier, posed by the game's own code (seat.cpp). python ride.py SKIN.npz TEXTURES OUT.jpg "SPEC SPEC ..." [view]
A SPEC is seat.cpp's: Clip,at,arms,left,armsAt,look,mount,lean. RIDER names the soldier's meshes, WEAR the tack."""
import os, struct, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
import show
from PIL import Image

ROOT = Path(__file__).resolve().parents[2] / 'unreal/Strand'


def smesh(name):
    b = (ROOT / f'Content/StrandData/{name}.smesh').read_bytes(); n, m = struct.unpack('<II', b[4:12]); v = np.frombuffer(b, '<f4', n * 17, 12).reshape(-1, 17); return v, np.frombuffer(b, '<u4', m, 12 + n * 68).reshape(-1, 3)


if __name__ == '__main__':
    skin, tex, out, specs = sys.argv[1:5]; view = sys.argv[5] if len(sys.argv) > 5 else 'q'; specs = specs.split(); work = Path(tempfile.mkdtemp())
    subprocess.check_call([os.environ.get('SEAT', './seat'), os.environ['SANIM'], work / 'm.bin', *specs]); M = np.fromfile(work / 'm.bin', '<f4').reshape(len(specs), -1, 3, 4)
    st = show.Stage(skin, tex, samples=10); st.tex = str(ROOT / 'Art/Textures'); pics = []
    for k in filter(None, os.environ.get('RIDER', 'levy_swordsman_lod0').split(',')):
        v, t = smesh(k); kind = 'Levy' if k.startswith('levy') else 'Wardens'; mat = show.bpy.data.materials.get('man') or st.textured('man', f'T_{kind}_BaseColor.jpg', f'T_{kind}_Normal.jpg', f'T_{kind}_ORM.jpg')
        st.add(k, v[:, :3], v[:, 6:8] * [1, -1] + [0, 1], t, v[:, 8:12] + 42, v[:, 12:16], mat, v[:, 3:6])
    for i, m in enumerate(M): st.pose(m); f = str(work / f'{i}.jpg'); st.shot(f, *show.VIEWS[view]); pics.append(Image.open(f).convert('RGB'))
    col = min(3, len(pics)); a, b = pics[0].size; S = Image.new('RGB', (a * col, b * -(-len(pics) // col))); [S.paste(p, ((i % col) * a, (i // col) * b)) for i, p in enumerate(pics)]; S.save(out, quality=90)
