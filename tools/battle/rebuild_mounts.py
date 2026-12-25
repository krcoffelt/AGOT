"""Convert the supplied Drogon and knight to Strand. Run from repository root
after npm install, with numpy, scipy and pillow. Output is a staging project.
"""
from pathlib import Path
import argparse, io, json, shutil, struct, subprocess, sys
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial.transform import Rotation
from PIL import Image
import bake_unreal as bake
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'battlekit'))
from kit import Mesh, Rig, nrm, sstep, img_bytes, write_glb

SRC = Path('public/models')
HIP = np.array([0.,4.7,0.])
UNIT = 26.3 / 42.07

def skeleton(g, folder, scale):
    info = json.loads((folder/'rig.json').read_text())
    skin = g.j['skins'][0]
    ib = g.get(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float)
    assert info['names'] == [g.j['nodes'][n]['name'] for n in skin['joints']]
    rest = np.linalg.inv(ib)[:,:3,3]
    rig = Rig()
    index = info['names'].index
    names = {'Bip002-Head':'head','Bip002-Spine3':'chest'}
    rig.names = [names.get(k,k) for k in info['names']]
    rig.par = info['parents']
    rig.pos = list(rest * UNIT * scale)
    seat = rig.add('Saddle', 'chest', [0,0,0])
    for joint,parent,pivot in info['rider'][1:]:
        rig.add(joint,parent,pivot)
    for i in range(4): rig.add('Mantle'+str(i),'Rider',[0,0,0])
    clips = []
    for name, frames in info['clips'].items():
        mat = np.fromfile(folder/(name+'.f32'),'<f4').reshape(frames,seat+1,4,4).transpose(0,1,3,2).astype(float)
        assert np.allclose(mat[0], mat[-1], atol=.0001), name
        # Keep every source pivot and parent, expressing rotations relative to
        # the bind axes. This also removes the centimetre scale on the root.
        pos = mat[:,:,:3,3]*scale + HIP
        # The web socket is inside the crest. Seat the actual scan on the
        # measured dorsal ridge, with the saddle skirts embedded by ~6 cm.
        pos[:,seat,1]+=.487*scale
        rot = mat[:,:seat,:3,:3] @ ib[None,:,:3,:3] / UNIT
        seatrot = mat[:,seat,:3,:3]
        a = np.linspace(0,2*np.pi,frames)
        local = np.fromfile(folder/(name+'Rider.f32'),'<f4').reshape(frames,len(info['rider']),4,4).transpose(0,1,3,2)
        # Check the actual ball of each boot, which stays in the stirrup
        # while the heel rises. The rider's local frame is the saddle.
        boots = [k for k,(joint,_,_) in enumerate(info['rider']) if joint.startswith('Boot')]
        feet = local[:,boots] @ np.array([0.,-.045,.084,1.])
        assert len(boots)==2 and np.max(np.ptp(feet,axis=0))<.001, name
        # Test cyclic acceleration including the seam. Limits in m/s²
        # at unit scale allow full power strokes but catch clipped tips.
        wings = mat[:-1,:,:3,3][:,[index('Bip002-'+s+'-Finger02') for s in 'LR']]
        acc = (np.roll(wings,1,0)+np.roll(wings,-1,0)-2*wings)*((frames-1)/1.6)**2
        assert np.max(np.linalg.norm(acc,axis=2)) < (260 if name.startswith('Fly') else 12), name
        assert np.all(np.ptp(wings,axis=0).max(axis=1)>.02), name
        mounted = seatrot[:,None] @ local[:,:,:3,:]
        rider = mounted[:,1,:,:3]
        cloak = []
        trail = []
        for i in range(4):
            # Cloth nearest the collar follows the rider. Let the hem
            # stream behind it with a second, shorter wind ripple.
            wave = a - .45*i
            give = (i+1)/4
            flutter = .046*np.sin(2*wave-.4) + .022*np.sin(3*wave)
            lift = .11*np.sin(wave-.8) if name.startswith('Fly') else .042*np.sin(wave-.8)
            swing = Rotation.from_euler('y',(.067*give*np.cos(wave+.4))[:,None]).as_matrix()
            cloth = Rotation.from_euler('x',(.15+give*(lift+flutter))[:,None]).as_matrix()
            cloak.append(rider @ swing @ cloth)
            trail.append(pos[:,seat]+mounted[:,1,:,3]-rider @ rig.pos[seat+1])
        pos = np.concatenate([pos[:,:seat],pos[:,seat:seat+1]+mounted[:,:,:,3],np.stack(trail,1)],axis=1)
        rot = np.concatenate([rot,mounted[:,:,:,:3],np.stack(cloak,1)],axis=1)
        parent = np.maximum(rig.par,0)
        inv = rot[:,parent].transpose(0,1,3,2)
        inv[:,0] = np.eye(3)
        rel = pos - pos[:,parent]
        rel[:,0] = pos[:,0]
        t = (inv @ rel[...,None])[...,0]
        q = Rotation.from_matrix((inv @ rot).reshape(-1,3,3)).as_quat().reshape(frames,-1,4)
        assert np.isfinite(q).all()
        absolute = np.asarray(rig.pos)
        base = absolute - absolute[parent]
        base[0] = absolute[0]
        trans = {key:t[:,k] for k,key in enumerate(rig.names) if np.max(np.abs(t[:,k]-base[k]))>.00001}
        quats = {key:q[:,k] for k,key in enumerate(rig.names) if np.max(np.abs(q[:,k,:3]))>.00001}
        clips.append((name,np.linspace(0,1.6,frames),quats,trans))
    points = {k:rig.pos[index(v)].tolist() for k,v in [('mouth','Dummy001'),('saddle','Bip002-Spine3'),('eye','Bip002-Head')]}
    return rig,clips,points

def refine(part):
    # Interpolate the sculpt with a shared cubic edge, including along UV cuts.
    # Never average coincident front/back membrane normals together.
    p,n,uv,j,w,f = part.arrays()
    ab,rev=np.unique(np.sort(np.stack([f,np.roll(f,-1,axis=1)],2).reshape(-1,2),1),axis=0,return_inverse=True)
    i,k=ab.T
    d=p[k]-p[i]
    h=((d*n[k]).sum(1)[:,None]*n[k]-(d*n[i]).sum(1)[:,None]*n[i])*.125
    h*=sstep(.25,.86,(n[i]*n[k]).sum(1))[:,None]
    mid=(p[i]+p[k])*.5
    # Weld midpoint offsets on coincident edge pairs to keep hard seams shut.
    _,group=np.unique(np.round(mid,5),axis=0,return_inverse=True)
    group=group.ravel()
    h=np.column_stack([np.bincount(group,x)/np.bincount(group) for x in h.T])[group]
    weights=np.zeros((len(i),int(j.max())+1),np.float32)
    for v in (i,k):
        np.add.at(weights,(np.arange(len(i))[:,None],j[v]),w[v]*.5)
    ids=np.argpartition(weights,-4,axis=1)[:,-4:]
    mw=np.take_along_axis(weights,ids,axis=1)
    mw/=mw.sum(1,keepdims=True)
    a,b,c=f.T
    x,y,z=(rev.reshape(-1,3)+len(p)).T
    faces=np.vstack([np.c_[a,x,z],np.c_[x,b,y],np.c_[z,y,c],np.c_[x,y,z]])
    m=Mesh()
    m.add(np.vstack([p,mid+h]),np.vstack([n,nrm(n[i]+n[k])]),np.vstack([uv,(uv[i]+uv[k])*.5]),faces,
          np.vstack([j,ids]),np.vstack([w,mw]))
    return m

def parts(g,knight,rig,scale,pale,folder):
    result={}
    for part in g.j['meshes'][0]['primitives']:
        a=part['attributes']
        p=g.get(a['POSITION']).astype(float)
        head=part['material']==1
        # Paired crown horns sweep high on Ashwing. Cindermaw has a broader
        # skull, heavier neck, and more widely splayed cheek spikes.
        x,y,z=p.copy().T
        # The outside wing digits also reach forward of the neck at bind.
        # Exclude them from all of the head / neck shape adjustments.
        neck=1-sstep(1.62,2.6,np.abs(x))
        crest=sstep(7.1,8.6,y)*sstep(7.5,8.1,z)*neck
        face=sstep(7.2,9.1,z)*neck
        p[:,1]+=crest*(.39 if pale else -.18)
        p[:,2]-=crest*(.45 if pale else .16)
        p[:,0]*=1+(.05 if pale else .22)*face+(.05 if pale else .16)*sstep(0,4,z)*(1-face)*(1-sstep(1.2,3,np.abs(x)))
        p[:,2]+=sstep(9.55,11.45,z)*(.25 if pale else -.08)
        m=Mesh()
        m.add(p*UNIT*scale,g.get(a['NORMAL']),g.get(a['TEXCOORD_0']),g.get(part['indices']).reshape(-1,3).astype(int),
              g.get(a['JOINTS_0']).astype(int),g.get(a['WEIGHTS_0']))
        result['hide' if head else 'wingskin']=m
    m=Mesh()
    for piece,part in enumerate(knight.j['meshes'][0]['primitives']):
        a=part['attributes']
        p=knight.get(a['POSITION']).astype(float)
        uv=knight.get(a['TEXCOORD_0']).copy()
        saddle=part['material']==1
        if saddle: uv[:]=[.003,.003]
        drape=knight.get(a['COLOR_0'])[:,0]
        # Free fabric starts behind the seat. Measure from the shoulder
        # seam so all four mantle joints carry part of the drape.
        u=np.clip((-p[:,2]-.43)*4.25,0,2.999)
        l=np.floor(u).astype(int)
        f=u-l
        ids=np.fromfile(folder/f'{piece}skinIndex.bin','<u2').reshape(len(p),4)+rig['Saddle']
        skin=np.fromfile(folder/f'{piece}skinWeight.bin','<f4').reshape(len(p),4)
        if saddle: drape=np.zeros_like(drape)
        ids=np.column_stack([ids,rig['Mantle0']+l,rig['Mantle1']+l])
        weights=np.column_stack([skin*(1-drape[:,None]),drape*(1-f),drape*f])
        order=np.argsort(-weights,axis=1)[:,:4]
        j=np.take_along_axis(ids,order,axis=1)
        w=np.take_along_axis(weights,order,axis=1)
        w/=w.sum(1,keepdims=True)
        m.add(p,knight.get(a['NORMAL']),uv,knight.get(part['indices']).reshape(-1,3).astype(int),j,w)
    result['knight']=m
    return result




def image(g,i):
    v=g.j['bufferViews'][g.j['images'][i]['bufferView']]
    return np.array(Image.open(io.BytesIO(g.bin[v['byteOffset']:][:v['byteLength']])).convert('RGB'))

def paint(g,k,part,pale):
    if part=='knight':
        color=image(k,1)
        normal=image(k,0)
        pack=image(k,2)
        pack[:,:,0]=255
        # The scan is almost black, and vanished against the dragon from the chase view. Lift it, and give
        # each rider the colour of their side: the blacks' red, the greens' green.
        v=color.astype(np.float32)/255
        lum=v@np.array([.3,.59,.11],np.float32)
        red=sstep(.004,.05,v[:,:,0]-np.maximum(v[:,:,1],v[:,:,2]))[:,:,None]*(1-sstep(.30,.42,lum))[:,:,None]
        cloth=np.clip(v.max(2),0,1)[:,:,None]**.62*np.array([.74,.14,.12] if pale else [.19,.50,.28],np.float32)
        color=np.uint8(np.clip((v**.66*(1-red)+cloth*red)*255,0,255))
        color[:8,:8]=[61,43,32]
        pack[:8,:8]=[255,158,0]
        normal[:8,:8]=[128,128,255]
    else:
        head=part=='hide'
        a=image(g,int(head)).astype(np.float32)/255
        h,w=a.shape[:2]
        y,x=np.ogrid[:h,:w]
        lum=.26*a[:,:,0]+.65*a[:,:,1]+.09*a[:,:,2]
        eye=np.clip(1-((x/w-.264)**2+(y/h-.61)**2)*910,0,1).astype(np.float32) if head else np.zeros_like(lum)
        hot=sstep(.032,.13,a[:,:,0]-a[:,:,1]).astype(np.float32)
        tint=np.array([.91,1.02,1.13] if pale else [1.12,.94,.82],np.float32)
        base=a**.815*tint
        if pale:
            ash=np.stack([lum*.93,lum*1.12,lum*1.19],2)**.655
            base+=((ash-base)*(.78-.73*hot[:,:,None]))
        else:
            base[:,:,0]+=.091*hot
        # Relief from broad scale plates, fine carved edges and recessed folds.
        soft=gaussian_filter(lum,1.25)
        relief=gaussian_filter(lum,.52)-gaussian_filter(lum,5.8)
        grain=lum-soft
        micro=np.random.default_rng(90).standard_normal(lum.shape,dtype=np.float32)*.006
        height=(relief*4.3+grain*.52+micro)*(1-eye)
        dy,dx=np.gradient(height)
        nz=1/np.sqrt(dx*dx+dy*dy+1)
        normal=np.stack([-dx*nz,dy*nz,nz],2)*.5+.5
        occlusion=np.clip(1+np.minimum(relief,0)*2.05,.47,1)
        rough=np.clip(.665-.39*lum-.98*relief-.105*hot,.29,.84)*(1-.74*eye)
        pack=np.stack([occlusion,rough,np.zeros_like(rough)],2)
        base+=.28*grain[:,:,None]
        base+=eye[:,:,None]*a*np.array([.73,.69,.23])
        color,normal,pack=[np.uint8(np.clip(v*255,0,255)) for v in [base,normal,pack]]
    return dict(name=part,double=True,color=img_bytes(color,96),normal=img_bytes(normal,97),orm=img_bytes(pack,94),metal=1)

def distant(m,step):
    p,n,uv,j,w,f=m.arrays()
    # Collapse within spatial cells, retaining an actual artist vertex and its weights.
    key=np.round(p/step).astype(int)
    _,rep,ix=np.unique(key,axis=0,return_index=True,return_inverse=True)
    f=ix.ravel()[f]
    f=f[np.all(f!=np.roll(f,1,axis=1),axis=1)]
    out=Mesh()
    out.add(p[rep],n[rep],uv[rep],f,j[rep],w[rep])
    return out

def build(folder):
    if folder.resolve() == Path('unreal/Strand').resolve():
        raise ValueError('Choose a staging folder and use --install to merge only the mounts.')
    bake.ROOT=folder
    art=folder/'Art'
    (art/'Textures').mkdir(parents=True,exist_ok=True)
    subprocess.run(['node','tools/battle/sample_mount.mjs',str(folder)],check=True)
    g= bake.Glb(SRC/'drogon_rig.glb')
    knight=bake.Glb(SRC/'rider_knight.glb')
    manifest=[]
    for kind,scale in [('Pale',1.18),('Rust',1.39)]:
        pale=kind=='Pale'
        rig,clips,points=skeleton(g,folder,scale)
        base=parts(g,knight,rig,scale,pale,folder)
        materials=[]
        mats=[]
        meshes=[[],[],[]]
        for i,(key,m) in enumerate(base.items()):
            mat=paint(g,knight,key,pale)
            mats.append(mat)
            label={'hide':'Hide','wingskin':'WingSkin','knight':'Knight'}[key]
            record=dict(name=key,TwoSided=True)
            for t,suffix in [('color','BaseColor'),('normal','Normal'),('orm','ORM')]:
                path=f'Textures/T_{kind}_{label}_{suffix}.jpg'
                (art/path).write_bytes(mat[t])
                record[suffix]=path
            materials.append(record)
            near=m if key=='knight' else refine(m)
            mid=distant(m,.022) if key=='knight' else m
            far=distant(m,.087 if key=='knight' else .115)
            for lod,mesh in zip(meshes,(near,mid,far)):
                lod.append((key,mesh,i))
        counts={'lod'+str(i):sum(m.tris() for _,m,_ in lod) for i,lod in enumerate(meshes)}
        for i,lod in enumerate(meshes):
            name='dragon_'+kind.lower()+('' if not i else '_lod'+str(i))+'.glb'
            write_glb(art/name,lod,rig,clips if not i else [],mats if not i else [],points)
            entry=dict(file=name,type='dragon',materials=materials)
            if not i: entry.update(joints=len(rig.names),points=points,triangles=counts,clips=[c[0] for c in clips])
            manifest.append(entry)
        print(kind,counts,flush=True)
    (art/'manifest.json').write_text(json.dumps({'models':manifest},indent=1))
    bake.main()
    # the skeletons Core/StrandBeast.cpp poses, beside the .sanim files
    subprocess.run([sys.executable,'tools/dragonkit/beast_rig.py',str(folder)],check=True)

def verify_wings(folder, stem, matrices):
    """Measure the runtime skin rows after baking, including each loop seam."""
    model = bake.Glb(folder/'Art'/(stem+'.glb'))
    skin = model.j['skins'][0]
    names = [model.j['nodes'][node]['name'] for node in skin['joints']]
    inverse = model.get(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    # Drop duplicate endpoints before differentiating. Units are metres at
    # scale 1 so both mounts must pass the same motion limits.
    rows = matrices.reshape(6,97,len(names),3,4)[:,:-1]
    scale = {'dragon_pale':1.18, 'dragon_rust':1.39}[stem]
    pivots = (rows @ np.linalg.inv(inverse))[...,3] / scale
    for side in 'LR':
        def joint(key):
            return names.index(f'Bip002-{side}-{key}')
        fingers = [joint(f'Finger{i}2') for i in range(5)]
        p = pivots[:,:,[joint('Forearm'),joint('Hand'),*fingers]]
        # Breathing fire must not pull the wing out of phase.
        assert np.max(np.abs(p[:3]-p[3:])) < .025, (stem, side, 'jaw coupling')
        acceleration = (np.roll(p,1,1)+np.roll(p,-1,1)-2*p) * 60**2
        assert np.all(np.linalg.norm(acceleration,axis=-1).max(axis=(1,2)) <
                      [12,260,12,12,260,12]), (stem, side, 'acceleration')
        # The glide should stay taut. On the power stroke the elbow
        # reverses first, followed by the wrist and then the leading tip.
        assert np.ptp(p[0,:,2:,1],axis=1).max() < .65, (stem, side, 'slack glide')
        elbow, wrist, tip = p[1,:,:3,1].argmin(0)
        assert elbow < wrist < tip and 7 <= tip-elbow <= 17, (stem, side, 'lag')
        ratio = abs(p[1,72,2,0]/p[1,32,2,0])
        assert .68 < ratio < .88, (stem, side, 'fold')
        # The auxiliary chains between fingers must move independently
        # even after subtracting the rotation of the parent finger.
        for i in range(5):
            parent = joint(f'Finger{i}')
            children = model.j['nodes'][skin['joints'][parent]]['children']
            panel, = [skin['joints'].index(n) for n in children
                      if model.j['nodes'][n]['name'].startswith('Bone')]
            rel = rows[1,:,parent,:,:3].transpose(0,2,1) @ rows[1,:,panel,:,:3]
            assert np.ptp(rel,axis=0).max() > .025, (stem, side, i, 'stiff membrane')
        print(f'{stem} {side}: elbow to tip {tip-elbow} frames, recovery reach {ratio:.1%}')

def verify(folder):
    data=folder/'Content/StrandData'
    for kind in ('pale','rust'):
        stem='dragon_'+kind
        raw=(data/(stem+'.sanim')).read_bytes()
        magic,count,clips,rows=struct.unpack_from('<4sIII',raw)
        assert (magic,count,clips)==(b'SANM',310,6)
        assert rows==6*97
        table=[struct.unpack_from('<16sIIf',raw,16+28*i) for i in range(clips)]
        assert [k.rstrip(b'\0').decode() for k,*_ in table]==['Glide','Fly','Dive','Breathe','FlyFire','DiveFire']
        matrices=np.frombuffer(raw,'<f4',offset=16+28*clips).reshape(rows,count,3,4)
        assert np.isfinite(matrices).all()
        verify_wings(folder,stem,matrices)
        for i,(_,first,last,duration) in enumerate(table):
            assert first==i*(rows//6) and last+1==(i+1)*(rows//6)
            assert duration>0 and np.allclose(matrices[first],matrices[last],atol=.0001)
            # Remove the saddle rotation to detect a frozen rider joint.
            rotations=matrices[first:last+1,291:306,:,:3]
            relative=rotations[:,0:1].transpose(0,1,3,2) @ rotations[:,1:]
            assert np.allclose(np.linalg.det(relative),1.,atol=.0002)
            assert np.all(np.ptp(relative,axis=0).max(axis=(1,2))>.001)
        for level in ('','_lod1','_lod2'):
            parts = ('hide','wingskin','knight')
            for part in (parts if level else parts+('tack',)):
                raw=(data/f'{stem}{level}_{part}.smesh').read_bytes()
                magic,n,t=struct.unpack_from('<4sII',raw)
                assert magic==b'SMSH' and t%3==0 and len(raw)==12+68*n+4*t
                v=np.frombuffer(raw,'<f4',count=17*n,offset=12).reshape(n,17)
                assert np.isfinite(v).all() and np.allclose(v[:,12:16].sum(1),1,atol=.0001)
                assert v[:,8:12].max()<count and v[:,8:12].min()>=0
                assert np.frombuffer(raw,'<u4',offset=12+68*n).max()<n
                if part=='knight':
                    assert v[:,8:12].max()==count-1
                    if not level:
                        active=set(v[:,8:12][v[:,12:16]>.01].astype(int))
                        assert set(range(291,count))<=active
                if part=='tack':
                    assert np.all(v[:,8]==291) and np.all(v[:,12]==1)
                    assert np.all((v[:,6:8]>=0) & (v[:,6:8]<=1))

def install(folder):
    root=Path('unreal/Strand')
    manifest=root/'Art/manifest.json'
    merged=json.loads(manifest.read_text())
    mounts={m['file']:m for m in json.loads((folder/'Art/manifest.json').read_text())['models']}
    merged['models']=[mounts.pop(m['file'],m) for m in merged['models']]
    assert not mounts
    for kind in ('Pale','Rust'):
        for sub,pattern in [('Art/Textures','T_'+kind+'_*'),('Art','dragon_'+kind.lower()+'*.glb'),
                            ('Content/StrandData','dragon_'+kind.lower()+'*')]:
            for file in (folder/sub).glob(pattern):
                shutil.copyfile(file,root/sub/file.name)
    for file in (folder/'Content/StrandData').glob('rider_*.*'):
        if file.suffix in ('.smesh', '.sanim'):
            shutil.copyfile(file,root/'Content/StrandData'/file.name)
    manifest.write_text(json.dumps(merged,indent=1))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--install',action='store_true')
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if not args.verify_only:
        build(args.folder)
    verify(args.folder)
    if args.install and not args.verify_only:
        install(args.folder)

