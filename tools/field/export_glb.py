"""Export the highest detail field kit for inspection and editing in Blender.
The game only needs the SMSH files. This standalone GLB packs its own textures.
"""
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

from models import OUT

MAPS = OUT.parents[1] / 'Art/Field'
FIELD = ['pine', 'lean', 'snag', 'tor', 'slab', 'shingle', 'marram', 'gorse', 'sward', 'heather']
TOWN = [f'home{i}' for i in range(6)] + ['keep','gate','wall','tower','redstall','bluestall']
PALETTE = np.array([
    [.245,.216,.173],[.53,.411,.25],[.067,.031,.014],[.225,.05,.018],
    [.064,.082,.102],[.009,.014,.018],[.156,.082,.032],[.32,.018,.013],
    [.038,.119,.121],[.77,.59,.286],[.123,.045,.021],[.41,.31,.177]], dtype='f')


def export(path):
    blob = bytearray()
    doc = dict(asset={'version': '2.0'}, scene=0, scenes=[{'nodes': []}],
               meshes=[], nodes=[], bufferViews=[], accessors=[], images=[], textures=[], materials=[])

    def add(key, **attrs):
        doc[key].append(attrs)
        return len(doc[key])-1

    def view(data):
        i = add('bufferViews', buffer=0, byteOffset=len(blob), byteLength=len(data))
        blob.extend(data)
        blob.extend(bytes(-len(blob) % 4))
        return i

    def accessor(data):
        n = data.shape[1] if data.ndim == 2 else 1
        return add('accessors', bufferView=view(data.tobytes()), count=len(data),
                   componentType=5125 if n == 1 else 5126, type='VEC'+str(n) if n > 1 else 'SCALAR',
                   min=data.reshape(-1, n).min(0).tolist(), max=data.reshape(-1, n).max(0).tolist())

    def texture(name, alpha=False):
        path = MAPS / f'T_{name}.jpg'
        if not path.exists():
            path = path.with_suffix('.png')
        data = path.read_bytes()
        mime = 'image/jpeg' if path.suffix == '.jpg' else 'image/png'
        if alpha:
            pixels = Image.open(path).convert('RGB')
            pixels.putalpha(Image.open(MAPS / f"T_{name.split('_')[0]}_Alpha.jpg").convert('L'))
            buffer = io.BytesIO()
            pixels.save(buffer,'PNG')
            data, mime = buffer.getvalue(), 'image/png'
        if name.endswith('_Normal'):
            # glTF uses +Y tangent space.
            pixels = np.array(Image.open(io.BytesIO(data)))
            pixels[:, :, 1] = 255-pixels[:, :, 1]
            buffer = io.BytesIO()
            Image.fromarray(pixels).save(buffer, 'PNG')
            data, mime = buffer.getvalue(), 'image/png'
        image = add('images', name=name, mimeType=mime, bufferView=view(data))
        return {'index': add('textures', source=image)}

    for name in ('Rind', 'Pine', 'Moss', 'Gorse', 'Marram', 'Town', 'Fern', 'Bramble', 'Ashlar', 'Tile'):
        surface = dict(metallicFactor=0., roughnessFactor=.84)
        props = {}
        if name in ('Rind', 'Moss', 'Fern', 'Bramble', 'Ashlar', 'Tile'):
            cutout = name in ('Fern','Bramble')
            surface['baseColorTexture'] = texture(name + '_BaseColor',cutout)
            props['normalTexture'] = texture(name + '_Normal')
            if cutout:
                props.update(alphaMode='MASK',alphaCutoff=.37)
            if name in ('Ashlar','Tile'):
                surface['metallicRoughnessTexture'] = props['occlusionTexture'] = texture(name+'_ORM')
        elif name in ('Pine', 'Gorse'):
            surface['baseColorTexture'] = texture(name)
            props.update(alphaMode='MASK', alphaCutoff=.31)
        add('materials', name=name, pbrMetallicRoughness=surface, doubleSided=True, **props)

    field = zip(FIELD, [-9,0,8,13,17,20,22,25,28,31], [0,0,0,2,2,2,4,3,4,3], strict=True)
    layout = [(name,x,0,index) for name,x,index in field]
    layout += [('fern',34,0,6),('bramble',37,0,7)]
    layout += [(name,x,-24,5) for name,x in zip(TOWN, [-29,-17,-5,7,19,31,76,-51,-73,-87,15,23], strict=True)]
    for name, x, z, index in layout:
        if name.endswith('stall'):
            z = -10
        raw = (OUT / f'field_{name}_lod0.smesh').read_bytes()
        count, size = struct.unpack_from('<II', raw, 4)
        v = np.frombuffer(raw, '<f4', count*17, 12).reshape(count, 17)
        f = np.frombuffer(raw, '<u4', size, 12+68*count).reshape(-1, 3)
        shade = v[:, 16:17]
        color = np.repeat(shade, 3, axis=1)
        uv = v[:,6:8].copy()
        ids = np.full(len(v),index)
        if name in ('marram', 'sward'):
            color = (.02 + shade**2 * np.array([.14, .17, .05], dtype='f'))
        elif name == 'heather':
            color *= [.82,.48,.86]
        elif name in TOWN:
            styles = v[:,8].astype(int)
            stone, roof = styles==0, np.isin(styles,[3,4,10])
            ids[stone], ids[roof] = 8,9
            uv[stone] *= .31
            uv[roof] *= .39
            color[~stone] *= PALETTE[styles[~stone]]
            color[roof] = np.clip(color[roof]*5.4,0,1)
        elif index == 0:
            ids[v[:,8]==1] = 1
        attrs = dict(POSITION=accessor(v[:, :3]), NORMAL=accessor(v[:, 3:6]),
                     TEXCOORD_0=accessor(uv), COLOR_0=accessor(color))
        parts = []
        for material in np.unique(ids[f[:,0]]):
            faces = f[ids[f[:,0]] == material]
            parts.append(dict(attributes=attrs,indices=accessor(faces.ravel()),material=int(material)))
        mesh = add('meshes', name=name, primitives=parts)
        node = add('nodes', name=name, mesh=mesh, translation=[x, 0, z])
        doc['scenes'][0]['nodes'].append(node)

    doc['buffers'] = [{'byteLength': len(blob)}]
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    with path.open('wb') as stream:
        stream.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(blob), len(header), b'JSON'))
        stream.write(header)
        stream.write(struct.pack('<I4s', len(blob), b'BIN\0'))
        stream.write(blob)


if __name__ == '__main__':
    export(Path(sys.argv[1]))
