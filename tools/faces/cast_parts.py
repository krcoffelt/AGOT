"""Stage atelier LOD0 characters for Strand's 17-joint palette.

python cast_parts.py PATH_TO_PRODUCTION OUTPUT_DIRECTORY [--grips-only]
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import numpy as np
import smesh

PARTS = {'skin','eye','hair','cloth','mail','steel','hide'}
BONES = ['root','pelvis'] + [f'spine_0{i}' for i in range(1,6)] + ['neck_01','neck_02','head']
BONES += [key+'_'+side for side in 'lr' for key in
          ('clavicle','upperarm','lowerarm','hand','thigh','calf','foot','ball')]
BONES += ['weapon_r','shield_l'] + [f'cape_{side}_0{i}' for side in 'lmr' for i in range(1,5)]
# StrandSeat.h Rest and StrandContact.h. The live rig has no independent
# clavicles, toes or cape. Lower cape rows follow the hips instead of the neck.
MAP = np.array([0,0,1,1,2,2,2,3,3,4, 2,5,6,7,8,9,10,10, 2,11,12,13,14,15,16,16,
                13,7] + [2,1,0,0]*3)
ARM = np.array([[.195,1.445,-.005],[.35929313,1.2184327,-.02],[.49083725,1.0131373,.015]])
LEG = np.array([[.1,.95,0],[.115,.52,.015],[.12,.095,-.02]])


def rotation(a,b):
    u,v = a/np.linalg.norm(a),b/np.linalg.norm(b)
    x,y,z = np.cross(u,v)
    k = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+k+k@k/(1+u@v)


def winding(p,n,f):
    a,b,c = p[f].transpose(1,0,2)
    return np.mean((np.cross(b-a,c-a)*n[f].mean(axis=1)).sum(axis=1)>0)


def native():
    grips = []
    for side in ('wardens','levy'):
        v,f = smesh.read(side+'_swordsman_tunic')
        assert winding(v[:,:3],v[:,3:6],f)>.95
        assert v[:,1].max()>1.5 and v[:,1].max()<1.6
        v,_ = smesh.read(side+'_swordsman_kit')
        palm = v[v[:,8]==7,:3]
        grips.append(np.median(palm,axis=0))
    assert np.allclose(*grips,atol=.004)
    return grips[0]


def without_gloves(v,f):
    """Discard the two complete leather glove islands, never cut through a cuff."""
    drop = np.zeros(len(v),dtype=bool)
    for joint,side in ((7,1),(13,-1)):
        # Flood from a palm vertex. Some of the same glove's vertices are
        # forearm weighted. Other leather components must remain untouched.
        palm = (v[:,8]==joint) & (v[:,12]>.8)
        if not palm.any():
            raise ValueError('No glove on joint %d' % joint)
        island = np.zeros(len(v),dtype=bool)
        island[np.flatnonzero(palm)[0]] = True
        while True:
            old = island.sum()
            island[f[island[f].any(axis=1)]] = True
            if island.sum()==old:
                break
        q = v[island]
        if not (island[palm].all() and np.all(np.isin(q[:,8],[joint,joint-1]))
                and (side*q[:,0]>.42).all() and (abs(q[:,1]-1.)<.119).all()
                and (abs(q[:,2])<.11).all() and np.mean(q[:,8]==joint)>.8):
            raise ValueError('Glove is no longer isolated from wrist or bracer')
        drop |= island
    keep = ~drop
    assert np.all(drop[f].all(axis=1)==drop[f].any(axis=1))
    compact = np.cumsum(keep)-1
    return v[keep],compact[f[keep[f[:,0]]]]


def convert(file,out,grip,grips_only=False):
    raw = file.read_bytes()
    magic,version,size,n,chunk = struct.unpack_from('<4sIII4s',raw)
    assert (magic,version,size,chunk)==(b'glTF',2,len(raw),b'JSON')
    g = json.loads(raw[20:20+n])
    assert raw[n+24:n+28]==b'BIN\0'
    data = memoryview(raw)[28+n:]
    def view(i):
        b = g['bufferViews'][i]
        assert b['buffer']==0 and 'byteStride' not in b
        start = b.get('byteOffset',0)
        return data[start:start+b['byteLength']]
    def acc(i):
        a = g['accessors'][i]
        dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        width = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        return np.frombuffer(view(a['bufferView']),dtype,count=a['count']*width,
                             offset=a.get('byteOffset',0)).reshape(-1,width)
    skin = g['skins'][0]
    assert [g['nodes'][i]['name'] for i in skin['joints']]==BONES
    ibm = acc(skin['inverseBindMatrices']).reshape(-1,4,4)
    assert np.allclose(ibm[:,:3,:3],np.eye(3))
    rest = -ibm[:,3,:3].astype(float)
    transforms = {}
    for base,sign in [(11,1),(19,-1)]:
        arm = ARM*[sign,1,1]
        assert np.allclose(rest[base],arm[0],atol=.001)
        assert np.allclose(rest[base+3:base+6],LEG*[sign,1,1],atol=.001)
        for j in range(2):
            a,b = rest[base+j:base+j+2]
            r = rotation(b-a,arm[j+1]-arm[j])
            hand_rotation = r
            r = r+np.outer(arm[j+1]-arm[j]-r@(b-a),b-a)/np.dot(b-a,b-a)
            assert np.linalg.norm(r@(b-a)+arm[j]-arm[j+1])<.0001
            transforms[base+j] = r,arm[j]-r@a
        transforms[base+2] = hand_rotation,arm[2]-hand_rotation@rest[base+2]
        transforms[27 if sign>0 else 26] = transforms[base+2]
    assert np.linalg.norm(transforms[13][0]@rest[27]+transforms[13][1]-grip)<.035
    assert np.allclose(rest[9],[0,1.60,.004],atol=.002)
    prefix = 'Cast'+file.parent.name+'_'
    done = set()
    for node in g['nodes']:
        if 'mesh' not in node:
            continue
        assert node['skin']==0 and not {'rotation','translation','matrix','scale'}.intersection(node)
        for prim in g['meshes'][node['mesh']]['primitives']:
            mat = g['materials'][prim['material']]
            part = mat['name']
            assert part in PARTS and part not in done and prim.get('mode',4)==4
            done.add(part)
            if grips_only and part!='hide':
                continue
            p,nrm,uv,col,j,w = [acc(prim['attributes'][key]) for key in
                               ('POSITION','NORMAL','TEXCOORD_0','COLOR_0','JOINTS_0','WEIGHTS_0')]
            assert j.max()<40 and col.dtype==np.uint8 and w.dtype==np.uint8
            assert np.all(w.sum(1)>0) and p[:,1].max()<2.2 and p[:,1].min()>-.1
            f = acc(prim['indices']).reshape(-1,3).astype(int)
            assert f.max()<len(p)
            w = w/w.sum(1,keepdims=True)
            v = np.zeros((len(p),17),np.float32)
            v[:,:3],v[:,3:6],v[:,6:8] = p,nrm,uv
            weights = np.zeros((len(p),17))
            for i in np.unique(j):
                amount = (w*(j==i)).sum(1)
                weights[:,MAP[i]] += amount
                if i in transforms:
                    r,offset = transforms[i]
                    sel = amount>0
                    v[sel,:3] += (p[sel]@r.T+offset-p[sel])*amount[sel,None]
                    v[sel,3:6] += (nrm[sel]@np.linalg.inv(r)-nrm[sel])*amount[sel,None]
            v[:,3:6] /= np.maximum(np.linalg.norm(v[:,3:6],axis=1,keepdims=True),1e-7)
            ids = np.argsort(-weights,axis=1)[:,:4]
            v[:,12:16] = np.take_along_axis(weights,ids,axis=1)
            v[:,8:12] = np.where(v[:,12:16]>0,ids,0)
            v[:,16] = -(1+col[:,:3].astype(np.int32)@[65536,256,1])
            assert np.isfinite(v).all() and np.allclose(v[:,12:16].sum(1),1)
            assert abs(winding(p,nrm,f)-winding(v[:,:3],v[:,3:6],f))<.05
            stem = prefix+part
            # Aethan wears blackened torso scales. Keep the brass trim and bright pauldrons.
            if stem=='CastH08_steel':
                v[v[:,16]==-(1+0x291107),16] = -(1+0x121210)
            if part=='hide':
                v,f = without_gloves(v,f)
            smesh.write(str(out/stem),v,f)
    if grips_only:
        assert 'hide' in done
        print(stem,len(v),'vertices',len(f),'triangles')
        return
    for mat in g['materials']:
        stem = prefix+mat['name']
        pbr = mat['pbrMetallicRoughness']
        for key,tex in [('BaseColor',pbr['baseColorTexture']),('ORM',pbr.get('metallicRoughnessTexture')),
                        ('Normal',mat.get('normalTexture'))]:
            if not tex:
                continue
            img = g['images'][g['textures'][tex['index']]['source']]
            ext = {'image/png':'.png','image/jpeg':'.jpg'}[img['mimeType']]
            (out/'Textures'/('T_'+stem+'_'+key+ext)).write_bytes(view(img['bufferView']))
    assert done==PARTS or done==PARTS-{'mail'}
    print(file.name,len(done),'materials',flush=True)


if __name__=='__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('source',type=Path)
    args.add_argument('output',type=Path)
    args.add_argument('--grips-only',action='store_true',help='write only the eight filtered hide meshes')
    opts = args.parse_args()
    src,out = opts.source.resolve(),opts.output.resolve()
    (out if opts.grips_only else out/'Textures').mkdir(exist_ok=True,parents=True)
    # Filtering an earlier stage also preserves any mesh winding repairs.
    if opts.grips_only and (src/'CastH01_hide.smesh').exists():
        if out==src:
            raise ValueError('Use a separate grip delivery directory')
        for i in range(1,9):
            name = f'CastH{i:02}_hide'
            v,f = without_gloves(*smesh.read(str(src/name)))
            smesh.write(str(out/name),v,f)
        sys.exit(0)
    grip = native()
    for i in range(1,9):
        convert(src/f'H{i:02}'/f'H{i:02}_LOD0.glb',out,grip,opts.grips_only)
