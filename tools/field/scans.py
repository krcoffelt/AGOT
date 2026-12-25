"""Bake the CC0 scan sources into Strand coordinates. See README for credits."""
import json
import shutil
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
from models import Mesh, OUT

CACHE = Path('.shots/haven')
ART = OUT.parents[1] / 'Art/Field'
SETS = dict(Ashlar='castle_wall_slates', Tile='roof_slates_02', Trail='brown_mud_rocks_01',
            Meadow='aerial_grass_rock', Rind='tree_bark_03', Loam='forrest_ground_01',
            Fern='fern_02', Bramble='shrub_02', Moss='rock_moss_set_01')


def scan(asset, part, name, scale, lod=0):
    data = json.loads((CACHE / (asset+'.gltf')).read_text())
    buf = (CACHE / (asset+'.bin')).read_bytes()
    node = data['nodes'][part]
    prim = data['meshes'][node['mesh']]['primitives'][0]

    def read(k):
        a = data['accessors'][k]
        b = data['bufferViews'][a['bufferView']]
        width = {'VEC2':2, 'VEC3':3, 'SCALAR':1}[a['type']]
        dtype = {5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']]
        assert 'byteStride' not in b
        return np.frombuffer(buf, dtype, width*a['count'],
                             b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width)

    rot = Rotation.from_quat(node.get('rotation',[0,0,0,1]))
    p,n,uv = [read(prim['attributes'][k]) for k in ['POSITION','NORMAL','TEXCOORD_0']]
    v = np.zeros((len(p),17), dtype='f')
    v[:,:3], v[:,3:6], v[:,6:8] = rot.apply(p)*scale, rot.apply(n), uv
    v[:,3:6] /= np.linalg.norm(v[:,3:6],axis=1,keepdims=True)
    frac = np.clip(v[:,1] / v[:,1].max(), 0, 1)
    v[:,8] = 1
    v[:,9] = frac**2*.58
    v[:,16] = .57+.43*np.sqrt(frac)
    mesh = Mesh(lod)
    mesh.verts = v
    faces = read(prim['indices']).reshape(-1,3)
    a,b,c = v[faces,:3].transpose(1,0,2)
    mesh.faces = faces[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-10]
    print(name,mesh.save(name))


if __name__ == '__main__':
    for label,asset in SETS.items():
        maps = {'Diffuse':'BaseColor','nor_dx':'Normal'}
        if label in ('Fern','Bramble'):
            maps['Alpha'] = 'Alpha'
        if label in ('Ashlar','Tile','Trail','Loam'):
            maps['arm'] = 'ORM'
        for key,suffix in maps.items():
            src = CACHE / f'{asset}_{key}.jpg'
            meta = json.loads((CACHE/(asset+'.json')).read_text())[key]['2k']['jpg']
            assert src.stat().st_size == meta['size'], src
            shutil.copyfile(src,ART/f'T_{label}_{suffix}.jpg')
    scan(SETS['Fern'],0,'fern',1.15)
    scan(SETS['Fern'],2,'fern',1.75,1)
    scan(SETS['Bramble'],3,'bramble',.95)
    scan(SETS['Moss'],3,'tor',1.15)
    scan(SETS['Moss'],0,'slab',.81)

