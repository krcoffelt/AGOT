"""P06 gate stairs. Run gate_stair.py [output directory] with numpy.
Metres Y up. The first rise starts at local Z=0 and the wall walk is at -17.
"""
from pathlib import Path
import sys
import struct
import zlib

import numpy as np
from pieces import Piece, A, STONE, WOOD, TILE, noise3


ROOT = Path(__file__).resolve().parents[2]/'unreal/Strand'
COUNT = 40
RISE, RUN = 8/COUNT, 17/COUNT
HALF = 2.04


def unpack(src):
    data = src.read_bytes()
    n,f,groups,size,packed,*bounds = struct.unpack_from('<5I6f',data,4)
    assert data[:4]==b'SPRP' and len(data)==48+packed
    raw = zlib.decompress(data[48:])
    assert len(raw)==size
    def matrix(dtype, width, offset, length=n):
        return np.frombuffer(raw,dtype,width*length,offset).reshape(width,length).T
    p = (matrix('<u2',3,0).cumsum(0)%65536)/65535*(np.array(bounds[3:])-bounds[:3])+bounds[:3]
    normals = matrix('i1',3,n*6)/127
    tex = matrix('<i4',2,n*9).cumsum(0)/2048
    rgb = matrix('u1',3,n*17)*(2./255)
    tri = matrix('<i4',3,n*20,f).cumsum(0)
    g = np.frombuffer(raw,'<u4',groups*2,n*20+f*12).reshape(groups,2)
    slot = np.repeat(g[:,0],g[:,1])
    assert tri.min()>=0 and tri.max()<n and len(slot)==f
    return p,normals,tex,rgb,tri,slot


def trestle(s):
    """Keep the existing footing, stringers, open trestles and wooden rails exactly."""
    backup = ROOT/'Saved/Scenery/BeforeDetail/siege_steps.sprop'
    p,normals,tex,rgb,tri,slot = unpack(backup if backup.is_file() else ROOT/'Art/Town/siege_steps.sprop')
    wood = tri[slot==WOOD]
    if len(wood)==41152:
        # Each of the old timber steps starts with a nineteen-ring board.
        # After the stone foot there is also a lower six-sided transverse bar.
        # Survey their entire lower skins before using the space above them.
        offset = 0
        for i in range(COUNT):
            origin = A(0,RISE*(i+1),-RUN*(i+.5))
            v = p[np.unique(wood[offset:offset+304])]-origin
            bottom = v[:171].reshape(19,9,3)[:,5:8]
            assert bottom[:,:,1].max()<-.047
            assert bottom[:,0,2].min()>RUN/2 and bottom[:,2,2].max()<-RUN/2
            assert bottom[0,:,0].max()<-2.039 and bottom[-1,:,0].min()>2.039
            offset += 304
            if i>=8:
                v = p[np.unique(wood[offset:offset+216])]-origin
                nose = v[:126].reshape(18,7,3)[:,2:5]
                assert nose[:,:,1].max()<-.146
                assert nose[:,0,2].min()>RUN/2 and nose[:,2,2].max()<.127
                assert nose[0,:,0].max()<-1.949 and nose[-1,:,0].min()>1.949
                offset += 216
        wood = wood[offset:]
    assert len(wood)==22080, 'Expected the original P06 handrails and trestles'
    for k,faces in ((STONE,tri[slot==STONE][:3450]),(WOOD,wood)):
        indices,remap = np.unique(faces,return_inverse=True)
        s.add(p[indices],tex[indices]*TILE[k],remap.reshape(-1,3),k,rgb[indices],N=normals[indices])


def slab(s,i,left,right,fracture):
    """A worn ashlar tread. The face returns beneath the lip, leaving headroom."""
    r = s.r
    y,z = RISE*(i+1),-RUN*(i+.5)
    depth = RUN/2
    # Stations include a few close cuts through one weathered seam. End
    # stations taper the underside *before* the original riser bar ends.
    x = [left,left+.017,left+.062,(left+right)*.5,right-.062,right-.017,right]
    if left<-1.946:
        x.extend([-1.945,-1.913])
    if right>1.946:
        x.extend([1.913,1.945])
    split = left+.33*(right-left)
    if fracture:
        x.extend([split-.007,split,split+.008])
    x = np.sort(x)
    m = len(x)
    assert np.all(np.diff(x)>.001)
    deep = (i>=8)&(np.abs(x)<1.945)
    thickness = np.where(deep,.143,.044)
    # Local y,z, clockwise from the heel as seen from the outer parapet.
    # The top plane is nominal, with shallow polished tracks and a chipped arris.
    grain = r.random()*11
    chips = r.uniform(.002,.009,m)
    chips[r.integers(1,m-1)] += r.uniform(.008,.018)
    ends = np.clip(1-np.minimum(right-x,x-left)/.028,0,1)
    rings,uvs,colours = [],[],[]
    tone = A(1.145,1.102,.993)*r.uniform(.87,1.095)
    for j,u in enumerate(x):
        nick = chips[j] + ends[j]*.008
        h = thickness[j]
        face = depth-ends[j]*.011
        profile = np.array([
            [-.024,-depth],[-.006-.014*ends[j],-depth+.009],[0,-depth+.03],
            [0,-.09],[0,.012],[0,.105],[-.002,face-.043-nick*.6],
            [-.009-.31*nick,face-.015],[-.019-nick*.27,face-.004],
            [-.027-nick*.18,face],[-.033-.29*(h-.044),face-.005],
            [-h+.005,face-.012],[-h,face-.023],[-h,.149],
            [-h+.005,.14],[-.04,.133],[-.041,.084],[-.042,-.076],
            [-.041,-depth+.017],[-.034,-depth+.005]])
        # On shallow stones the bottom of the small chamfer blends into the flat.
        if not deep[j]:
            profile[14:16,0] = [-.043,-.042]
        wear = .0054*np.exp(-((abs(u)-.62)/.37)**2)
        profile[2:7,0] -= wear + ends[j]*.009+r.uniform(0,.0016,5)
        if j==2:
            profile[2,0] = 0
        section = np.column_stack((np.full(len(profile),u),profile))
        if abs(u)==HALF:
            section[10:,0] *= .9996
        if fracture and abs(u-split)<.01:
            section[:,0] += .059*profile[:,1]+.008*np.sin(41*profile[:,1]+grain)
            if u==split:
                section[2:8,1] -= .0051
                section[7:12,2] -= .0046
        section[:,1] += y
        section[:,2] += z
        rings.append(section)
        # Map the tread, carved nose and soffit continuously along the stone.
        length = np.r_[0,np.linalg.norm(np.diff(profile,axis=0),axis=1).cumsum()]
        uvs.append(np.column_stack((np.full(len(profile),u),length)))
        value = np.array([.58,.84,.93,1.,1.,1.04,.99,.92,.88,.84,.75,
                          .69,.57,.51,.45,.4,.438,.45,.48,.53])
        if fracture and u==split:
            value = value*.33
        colours.append(tone*value[:,None])
    p = np.vstack(rings)
    n = len(profile)
    a = np.arange((m-1)*n)
    b = (a//n)*n+(a+1)%n
    f = np.r_[np.c_[a,b,a+n],np.c_[b,b+n,a+n]]
    # Both end cheeks are cut off square against the adjacent stone.
    q = np.arange(n)
    cap = np.c_[q,(q+1)%n,np.full(n,m*n)]
    f = np.r_[f,cap[:,::-1],cap+[n*(m-1),n*(m-1),1]]
    p = np.vstack((p,[left,y-.024,z+.165],[right,y-.024,z+.165]))
    uv = np.vstack((*uvs,[left,.345],[right,.345])) + r.uniform(0,2,2)
    c = np.vstack((*colours,tone*.76,tone*.76))
    stain = noise3(p*A(3.4,4.8,3.9),127)
    c *= (1+.105*stain+.084*noise3(p*17,17))[:,None]
    c *= 1-.27*np.clip(.9-p[:,1:2],0,1)
    assert p[:,1].max()<=y+.00001
    lower = p[:,1]<y-.046
    if lower.any():
        assert i>=8 and abs(p[lower,0]).max()<1.945 and (p[lower,2]-z).min()>=.139
    s.add(p,uv,f,STONE,c)


def stair():
    s = Piece(672)
    trestle(s)
    for i in range(COUNT):
        blocks = [4,5,4,3,5,4,4][i%7]
        cuts = np.linspace(-HALF,HALF,blocks+1)
        cuts[1:-1] += s.r.uniform(-.139,.139,blocks-1)
        for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
            slab(s,i,a+(.0024 if j else 0),b-(.0024 if j+1<blocks else 0),s.r.random()<.21)
    return s


def check(dest):
    p,n,uv,c,f,k = unpack(dest)
    assert (k==WOOD).sum()==22080
    stones = f[k==STONE][3450:]
    verts = p[np.unique(stones)]
    assert np.isfinite(verts).all() and np.isfinite(n).all()
    assert abs(verts[:,0].min()+HALF)<.0002 and abs(verts[:,0].max()-HALF)<.0002
    assert abs(verts[:,2].min()+17)<.0002 and abs(verts[:,2].max())<.0002
    row = np.floor(-p[stones][:,:,2].mean(1)/RUN).astype(int)
    for i in range(COUNT):
        local = p[np.unique(stones[row==i])]
        lo = local[:,1]-(i+1)*RISE
        assert abs(lo.max())<.0002
        assert lo.min()>=(-.144 if i>=8 else -.045)
        under = local[lo<-.046]
        if len(under):
            assert np.max(abs(under[:,0]))<1.946 and under[:,2].min()+(i+.5)*RUN>.137
    print('Verified 40 treads, 4.08 m wide, 8 m rise, 17 m run. Retained 22080 wood triangles.')


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Saved/Scenery/StairDelivery'
    out.mkdir(exist_ok=True,parents=True)
    stair().save(out,'siege_steps')
    check(out/'siege_steps.sprop')
