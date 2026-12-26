"""Stage R01 and R08 outfits, retaining the live soldier heads and equipment.

python tools/faces/duty_parts.py PATH_TO_PRODUCTION DUTY_DELIVERY
"""
import json
from pathlib import Path
import struct
import sys
import tempfile
import zlib

import numpy as np
import cast_parts
import smesh


def flat_png(path, color):
    """Constant RGB maps for a material that has only a masked base texture."""
    def chunk(tag, data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    header = struct.pack('>IIBBBBB',16,16,8,2,0,0,0)
    rows = (b'\0'+bytes(color)*16)*16
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)
                     +chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


def pelt(file, v, f):
    """Separate the shoulder pelt from the beard using the original GLB weights."""
    blob = file.read_bytes()
    n = struct.unpack_from('<I',blob,12)[0]
    scene = json.loads(blob[20:20+n])
    def attribute(key):
        a = scene['accessors'][attrs[key]]
        view = scene['bufferViews'][a['bufferView']]
        assert a['count']==len(v) and a['type']=='VEC4' and a['componentType']==5121
        assert view.get('byteStride',4)==4
        offset = 28+n+view.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(blob,dtype='u1',offset=offset,count=4*len(v)).reshape(-1,4)

    attrs, = [p['attributes'] for m in scene['meshes'] for p in m['primitives']
              if scene['materials'][p['material']]['name']=='hair']
    joints = attribute('JOINTS_0')
    dominant = joints[np.arange(len(v)),attribute('WEIGHTS_0').argmax(1)]
    keep = dominant!=cast_parts.BONES.index('head')
    if not np.array_equal(keep[f].any(axis=1),keep[f].all(axis=1)):
        raise ValueError('Head and pelt share a face')
    used,indices = np.unique(f[keep[f[:,0]]],return_inverse=True)
    return v[used],indices.reshape(-1,3)


def stage(src, dst):
    meshes = dst/'Content'/'StrandData'
    textures = dst/'Art'/'Cast'
    for folder in (meshes,textures):
        folder.mkdir(parents=True,exist_ok=True)
    grip = cast_parts.native()
    for role,parts in [('R01',('cloth','steel','hide','mail','pelt')),
                       ('R08',('cloth','steel','hide'))]:
        file = src/role/(role+'_LOD0.glb')
        # Use the same bind correction and glove removal as the heroes.
        with tempfile.TemporaryDirectory(dir=meshes) as tmp:
            work = Path(tmp)
            (work/'Textures').mkdir()
            cast_parts.convert(file,work,grip)
            for part in parts:
                stem = 'Cast'+role+'_'+part
                original = 'CastR01_hair' if part=='pelt' else stem
                v,f = smesh.read(str(work/original))
                if part=='pelt':
                    v,f = pelt(file,v,f)
                    assert not np.isin(v[:,8], [4,7,13]).any()
                    flat_png(textures/('T_'+stem+'_Normal.png'),(128,128,255))
                    flat_png(textures/('T_'+stem+'_ORM.png'),(255,214,0))
                if part=='hide':
                    assert not np.isin(v[:,8],[7,13]).any()
                assert np.isfinite(v).all() and f.min()>=0 and f.max()<len(v)
                assert v[:,8:12].min()>=0 and v[:,8:12].max()<17
                assert np.allclose(v[:,12:16].sum(1),1) and (v[:,16]<0).all()
                smesh.write(str(meshes/stem),v,f)
                q,g = smesh.read(str(meshes/stem))
                assert np.array_equal(v,q) and np.array_equal(f,g)
                for suffix in (('BaseColor',) if part=='pelt' else ('BaseColor','Normal','ORM')):
                    image, = (work/'Textures').glob('T_'+original+'_'+suffix+'.*')
                    (textures/('T_'+stem+'_'+suffix+image.suffix)).write_bytes(image.read_bytes())
                print(stem, len(v), 'vertices', len(f), 'triangles')


if __name__=='__main__':
    stage(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
