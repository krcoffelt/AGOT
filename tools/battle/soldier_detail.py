"""Build the close infantry layer from the same equipment used in first person."""
import argparse
import struct
from pathlib import Path

import numpy as np

if __package__:
    from .bake_unreal import Glb, ROOT, mesh_file, detail_module
    from .close_weapons import Weapon, gauntlet, vambrace, unit, data, WOOD, BRASS, IRON, HIDE
else:
    from bake_unreal import Glb, ROOT, mesh_file, detail_module
    from close_weapons import Weapon, gauntlet, vambrace, unit, data, WOOD, BRASS, IRON, HIDE


def read(path):
    raw = path.read_bytes()
    tag, n, size = struct.unpack_from('<4sII', raw)
    assert tag == b'SMSH'
    return (np.frombuffer(raw,'<f4',n*17,12).reshape(n,17).copy(),
            np.frombuffer(raw,'<u4',size,12+68*n).reshape(-1,3))


def take(v, faces):
    used, f = np.unique(faces, return_inverse=True)
    return v[used], f.reshape(-1,3)


def combine(a, b):
    v, f = a
    u, g = b
    return np.vstack([v,u]), np.vstack([f.reshape(-1,3),g.reshape(-1,3)+len(v)])


def hand(rest, j):
    return rest[j]+np.array([.044 if j==7 else -.044,-.070,.024])


def archery(rest, pale):
    # The stave is carried along local Z at bind. A separate nock joint pulls
    # the two halves of the string as the draw hand comes back to the cheek.
    bow = Weapon(7)
    h = hand(rest,7)
    z, y, x = np.eye(3)[::-1]
    length = .74 if pale else .62
    bow.lathe(h,z,[(-.115,.014),(-.08,.017),(.07,.017),(.119,.014)],HIDE,22)
    for k in range(-8,9):
        bow.lathe(h+.011*k*z,z,[(-.004,.016),(-.002,.018),(.004,.016)],BRASS if abs(k)==8 else HIDE,16)
    for sign in (-1,1):
        a = np.linspace(0,2*np.pi,19)[:,None]
        radial = np.cos(a)*x + np.sin(a)*y
        def layer(offset,mat,angles):
            rows=[]
            for t in np.linspace(.092/length,1,42):
                p=h+sign*length*t*z+y*(.195*t*t-.052*t**16)
                rows.append(p+(.018-.012*t*t+offset)*angles)
            bow.panel(rows,angles,mat)
        layer(0,WOOD,radial)
        layer(.0006,HIDE,radial[10:17])
        layer(.001,BRASS,radial[4:6])
        tip=h+sign*z*length+.143*y
        bow.lathe(tip,sign*z,[(-.022,.008),(-.012,.009),(.004,.008),(.018,.002)],IRON,15)
        end=h+.143*y
        bow.lathe(end,sign*z,[(0,.0018),(length,.0018)],HIDE,8)
        bow.vertices[-1][:9,8]=17
    bow.joint=18
    bow.lathe(np.zeros(3),z,[(0,.004),(.81,.004),(.812,.003)],WOOD,10)
    bow.lathe(np.zeros(3),z,[(.804,.0045),(.822,.012),(.872,.0004)],IRON,8,.43)
    for angle in np.arange(3)*np.pi*2/3:
        r=x*np.cos(angle)+y*np.sin(angle)
        p=np.array([z*.038,z*.045+r*.018,z*.154+r*.005,z*.162])
        for side in (-1,1):
            bow.panel([p,p-.005*r],side*np.cross(r,z),HIDE)
    for j,k,side in [(7,6,1),(13,12,-1)]:
        bow.joint=k
        vambrace(bow,rest[k],rest[j],side)
        bow.joint=j
        gauntlet(bow,hand(rest,j),z,rest[j],j==7,string=j==13)
    return data(bow)


def arrow_pose(rows, rest, shooting, taken=.06):
    h=hand(rest,7)
    base=h+[0,.143,0]
    out=np.zeros((len(rows),2,3,4))
    for i,row in enumerate(rows):
        t=i/(len(rows)-1)
        palm=row[7]@np.r_[h,1]
        loose=row[7]@np.r_[base,1]
        draw=row[13]@np.r_[hand(rest,13),1]
        weight=np.clip((t-taken)*(10 if taken<.1 else 20),0,1)*np.clip((.665-t)*24,0,1) if shooting else 0.
        nock=loose+weight*(draw-loose)
        out[i,0]=row[7]
        out[i,0,:,3]+=nock-loose
        if shooting and taken+.02<=t<.665:
            aim=unit(palm+row[7,:,2]*.052-nock)
            side=unit(np.cross(row[7,:,2],aim))
            out[i,1]=np.column_stack([side,np.cross(aim,side),aim,nock])
        else:
            out[i,1,:,3]=palm
    return np.concatenate([rows,out],axis=1)


def equipment(folder, name, rest):
    v, f=read(folder/(name+'_lod0.smesh'))
    # Drop all faces of the old props, including shield rims extending out
    # of the gear UV quadrant. The head and quiver get complete replacements.
    gear=(v[:,6]>=.5)&(v[:,7]>=.5)
    while True:
        border=f[gear[f].any(1)&~gear[f].all(1)]
        if not len(border): break
        gear[border]=True
    x,y,z=v[f,:3].mean(axis=1).T
    keep=~gear[f].any(1) & ~((y>1.498)&(abs(x)<.20))
    # The fitted boots overlap the hose above the shin.
    keep &= y>=.39
    if name.endswith('archer'):
        keep &= ~((z<-.147)&(y>1.058)&(abs(x)<.19))
    for k,j in [(6,7),(12,13)]:
        d=unit(rest[j]-rest[k])
        along=(v[f,:3].mean(1)-rest[k])@d
        keep &= ~((along>.072)&(abs(x)>.315)&(y>.79)&(y<1.24))
    body=take(v,f[keep])
    if name.endswith('archer'):
        kit=archery(rest,name.startswith('wardens'))
    else:
        u, arms=read(folder/(name+'_arms.smesh'))
        gloves=take(u,arms[np.isin(u[arms,8],[6,7,12,13,*range(32,62)]).all(1)])
        w, faces=read(folder/(name+'_weapon.smesh'))
        # Reuse the close kit's beveled planks but put the existing heraldry
        # back on their outer faces. Keep wood on all inner faces and edges.
        across=unit(rest[7]-rest[6])
        out=unit(np.cross([0,0,1],across))
        up=unit(np.cross(across,out))
        base=rest[6]*.28+rest[7]*.72+[.075,0,0]
        front=(w[:,8]==6)&(w[:,6]<.5)&(w[:,3:6]@out>.72)
        paint=front[faces].all(1)
        vv, ff=take(w,faces[paint])
        assert len(ff)>3500
        vv[:,6]=.625+np.clip((vv[:,:3]-base)@across*(.30/.8),-.122,.122)
        vv[:,7]=.6875-(vv[:,:3]-base)@up*(.36/1.12)
        body=combine(body,(vv,ff))
        kit=combine(gloves,take(w,faces[~paint]))
    # The closed glove geometry is authored around each handle in bind space.
    joints=kit[0][:,8:12]
    joints[:]=np.where(joints>=47,13,np.where(joints>=32,7,joints))
    return body,kit


def board_sets(coat, army):
    """Repaint only outward facing plank triangles, leaving the boss and rim intact."""
    v, f = coat
    front = ((v[:,8] == 6) & (v[:,6] > .50) & (v[:,7] > .51))[f].all(1)
    assert front.sum() > 3500
    parts = {'tunic':take(v,f[~front])}
    skin, triangles = take(v,f[front])
    parts['board0'] = (skin, triangles)
    # Keep shared vertices within each paint region. Splitting seams here
    # prevents bilinear interpolation across unrelated parts of the atlas.
    uv = skin[:,6:8]
    a,b = (uv[triangles].mean(1)-[.625,.6875]).T
    a /= .115
    b = (b-.034)/.13 if army=='wardens' else b/.112
    for j in (1,2,3):
        # Flaked paint on a field repair, diagonal band, quartered wood.
        line = b + .63*a
        scuff = .014*np.sin(32*a+27*b)+.009*np.cos(61*b)
        if j==1:
            exposed = (a>.49+scuff) | (a<-.55+scuff)
        elif j==2:
            exposed = (abs(line)>.49+scuff)
        else:
            exposed = ((a<-.10) ^ (b<.0)) & (a*a+b*b>.145)
        painted = take(skin,triangles[~exposed])
        wood, idx = take(skin,triangles[exposed])
        # Natural oak, from the same army atlas, with different grain origins.
        wood[:,6] = .875+(wood[:,6]-.625)*.81 + .009*(j-2)
        wood[:,7] = .675+(wood[:,7]-.6875)*.89
        parts['board'+str(j)] = combine(painted,(wood,idx))
    return parts


def combat(folder,name,kind,names,rest):
    raw=(folder/(name+'.sanim')).read_bytes()
    _,n,c,m=struct.unpack_from('<4sIII',raw)
    rows=np.frombuffer(raw,'<f4',offset=16+28*c).reshape(m,n,3,4)
    clips={key.rstrip(b'\0').decode():(sec,rows[a:b+1]) for key,a,b,sec in
           struct.iter_unpack('<16sIIf',raw[16:16+28*c])}
    extra=detail_module('soldier_combat').expand(kind,names,rest,clips)
    assert not clips.keys() & extra.keys()
    clips.update(extra)
    headers,frames,idx=[],[],0
    for key,(sec,r) in clips.items():
        assert len(key)<16 and np.isfinite(r).all() and r.shape[1:]==(17,3,4)
        headers.append(struct.pack('<16sIIf',key.encode(),idx,idx+len(r)-1,sec))
        frames.append(arrow_pose(r,rest,key in ('Attack','Shoot'),.115 if key=='Shoot' else .06) if kind=='archer' else r)
        idx+=len(r)
    data=np.concatenate(frames).astype('<f4')
    assert np.isfinite(data).all()
    (folder/(name+'_combat.sanim')).write_bytes(struct.pack('<4sIII',b'SANM',data.shape[1],len(headers),idx)
                                                  +b''.join(headers)+data.tobytes())


def build(project=ROOT, parts=('gear','armour','portraits','combat','paint','boards')):
    dest=project/'Content/StrandData'
    if 'paint' in parts:
        detail_module('soldier_portraits').paint(project/'Art/Textures')
    for army in ('wardens','levy'):
        for kind in ('swordsman','spearman','archer'):
            name=army+'_'+kind
            g=Glb(project/'Art'/(name+'.glb'))
            skin=g.j['skins'][0]
            names=[g.j['nodes'][i]['name'] for i in skin['joints']]
            rest=np.linalg.inv(g.get(skin['inverseBindMatrices']).reshape(-1,4,4))[:,3,:3].astype(float)
            if 'combat' in parts:
                combat(dest,name,kind,names,rest)
            meshes={}
            if 'gear' in parts:
                meshes['coat'],meshes['kit']=equipment(dest,name,rest)
            if ('boards' in parts or 'gear' in parts) and kind!='archer':
                coat=meshes['coat'] if 'coat' in meshes else read(dest/(name+'_coat.smesh'))
                meshes.update(board_sets(coat,army))
            for key in ('armour','portraits'):
                if key in parts:
                    for i in range(3):
                        meshes[key+str(i)]=detail_module('soldier_'+key).build(army,kind,i)
            for key,(v,f) in meshes.items():
                assert v.shape[1]==17 and f.min()>=0 and v[:,8:12].max() < (64 if key.startswith('portraits') else 19 if kind=='archer' else 17)
                assert np.isfinite(v).all() and np.all((v[:,6:8]>=0)&(v[:,6:8]<=1)), key
                mesh_file(dest/(name+'_'+key+'.smesh'),(v,f))
            print(name,{k:f.size//3 for k,(_,f) in meshes.items()},flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('project',nargs='?',type=Path,default=ROOT)
    build(args.parse_args().project)

