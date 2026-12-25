"""Prepare the --hero models for Unreal: pull textures out of each .glb into Textures/, with DirectX-style normals (green down).

  python unreal_set.py <hero dir> <Art dir>
"""
import sys, os, io, json, struct, glob, shutil
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
src, out = sys.argv[1:3]; tex = os.path.join(out, 'Textures'); os.makedirs(tex, exist_ok=True); NAMES = dict(hide='Hide', wingskin='WingSkin', masonry='Masonry', timber='Timber')
def dx(b): a = np.array(Image.open(io.BytesIO(b)).convert('RGB')); a[..., 1] = 255 - a[..., 1]; o = io.BytesIO(); Image.fromarray(a).save(o, 'JPEG', quality=94, subsampling=0); return o.getvalue()
def put(name, b, normal=False):
    p = os.path.join(tex, name)
    if not os.path.exists(p): open(p, 'wb').write(dx(b) if normal else b)
    return 'Textures/' + name
models = []; meta = {}
for j in glob.glob(os.path.join(src, '*.json')): d = json.load(open(j)); [meta.__setitem__(x['file'], x) for x in (d if isinstance(d, list) else [d])]
for f in sorted(glob.glob(os.path.join(src, '*.glb'))):
    n = os.path.basename(f); b = open(f, 'rb').read(); ln = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + ln]); B = b[28 + ln:]; img = lambda t: (lambda v: B[v['byteOffset']:v['byteOffset'] + v['byteLength']])(g['bufferViews'][g['images'][g['textures'][t['index']]['source']]['bufferView']]); e = dict(meta.get(n, {}), file=n.replace('_hero', ''), materials=[]); army = n.split('_')[0]
    for m in g.get('materials', []):
        k = m['name']; pbr = m['pbrMetallicRoughness']; r = dict(name=k)
        if k in ('wardens', 'levy'): r.update({s: put(f'T_{k.title()}_{s}.jpg', open(os.path.join(src, f'{k}_{t}.jpg'), 'rb').read(), s == 'Normal') for s, t in (('BaseColor', 'color'), ('Normal', 'normal'), ('ORM', 'orm'))})
        else:
            base = 'T_' + (n.split('_')[1].title() + '_' if k in ('hide', 'wingskin') else '') + NAMES[k]; r['BaseColor'] = put(base + '_BaseColor.jpg', img(pbr['baseColorTexture'])); r['Normal'] = put(base + '_Normal.jpg', img(m['normalTexture']), True)
            if 'metallicRoughnessTexture' in pbr: r['ORM'] = put(base + '_ORM.jpg', img(pbr['metallicRoughnessTexture']))
            else: r['Roughness'] = pbr['roughnessFactor']
        r['TwoSided'] = m.get('doubleSided', False); e['materials'].append(r); m.clear(); m.update(name=k, doubleSided=r['TwoSided'], pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=1))
    e['type'] = 'dragon' if n.startswith('dragon') else 'soldier' if army in ('wardens', 'levy') else 'prop'
    if g['asset'].get('extras'): e['points'] = g['asset']['extras']
    # keep only the geometry and animation bytes
    drop = {i['bufferView'] for i in g.pop('images', [])}; g.pop('textures', None); g.pop('samplers', None); nb = bytearray(); mp = {}; views = []
    for i, v in enumerate(g['bufferViews']):
        if i in drop: continue
        while len(nb) % 4: nb.append(0)
        o = v['byteOffset']; mp[i] = len(views); views.append(dict(v, byteOffset=len(nb))); nb += B[o:o + v['byteLength']]
    while len(nb) % 4: nb.append(0)
    g['bufferViews'] = views; [a.__setitem__('bufferView', mp[a['bufferView']]) for a in g['accessors']]; g['buffers'] = [dict(byteLength=len(nb))]; js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    open(os.path.join(out, e['file']), 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(nb)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(nb), 0x004E4942) + bytes(nb)); models.append(e); print(e['file'], e.get('triangles'), len(e.get('clips', [])))
json.dump(dict(units='metres', up='Y', forward='+Z', normalMaps='DirectX (green down)', orm='R occlusion, G roughness, B metallic', bridge=dict(bay=24, deckHeight=11, note='a pier every 24 m along Z, a span centred between two piers'), models=models), open(os.path.join(out, 'manifest.json'), 'w'), indent=1)
