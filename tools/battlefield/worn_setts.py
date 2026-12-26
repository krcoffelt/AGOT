"""G07/G08 limestone replacements for the existing market courses.

Run worn_setts.py [output_directory] [sett_f ...]. Sizes are metres, Y up.
The hairline and edge breaks are cuts into a continuous, closed surface.
"""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from pieces import A, Piece, STONE, unit


# The ground shader adds warmth. Two chalky repairs, two older worn stones.
# Each survey records tint, seam path in the local square, seam strength,
# corner rounding and the centres and widths of individual edge spalls.
STONES = {
    'sett_f': ((1.20,1.175,1.11), [-.51,-.39,-.20,-.075,.135,.23,.405],
               [.86,.67,.55,.92,.61,.48,.72], .12, [(1,-1,.43),(-1,.38,.21)]),
    'sett_g': ((1.13,1.12,1.07), [.38,.37,.26,.31,.21,.09,-.15],
               [1,.92,.48,.26,0,0,0], .095, [(-1,-1,.56),(.32,1,.19)]),
    'sett_h': ((.955,.978,1.015), [-.56,-.405,-.31,-.16,-.066,.20,.42],
               [.55,.72,.91,.66,.54,.99,.96], .23, [(-1,1,.46),(.65,-1,.35)]),
    'sett_i': ((1.02,1.018,.99), [-.30,-.21,-.085,-.01,.255,.37,.58],
               [0,0,0,.24,.61,.80,1], .195, [(1,-1,.52),(-1,.36,.35),(-.23,1,.32)]),
}


def sett(name):
    tint, path, strength, rounding, chips = STONES[name]
    s = Piece(2783+ord(name[-1]))
    r = s.r
    # One row across each bend. On intact stone the three seam columns spread
    # into the crown, so a stopped crack needs no overlapping patch or decal.
    rows = []
    for z,x,cut in zip([-1,-.71,-.365,.035,.31,.685,1],path,strength):
        lip = (.008+.014*cut) if cut else .135
        row = [-1,(x-1)*.5,x-lip,x,x+lip,(x+1)*.5,1]
        rows.append([(u,z) for u in row])
    uv = np.array(rows).reshape(-1,2)
    profile = np.zeros((7,7))
    profile[:,3] = strength
    cut = profile.ravel()
    # Vary where the bevel breaks along the edges. Cut depths are independent
    # of the radial wear so the fracture continues over the rounded shoulder.
    damage = np.zeros(len(uv))
    for x,z,span in chips:
        damage += np.maximum(0,1-np.linalg.norm(uv-[x,z],axis=1)/span)
    wear = np.abs(uv)**3
    outline = uv*(1-rounding*wear[:,::-1]*wear)
    outline[:,0] += .021*np.sin(uv[:,1]*4.5-.3)
    outline[:,1] += .017*np.sin(uv[:,0]*5.1+.65)
    if name in ('sett_g','sett_h'):
        outline = np.column_stack((-outline[:,1],outline[:,0]))
    if name=='sett_i':
        outline *= -1

    # Keep the central crown shallow, with a broader rolled edge on older setts.
    rise = np.max(np.abs(uv),axis=1)
    shoulder = .934-rounding*.36
    crown = .026-(.006+rounding*.016)*rise**3
    crown += .0018*np.sin(5*uv[:,0]+1.8*uv[:,1]) + r.uniform(-.0008,.0008,len(uv))
    crown -= .013*damage + .0048*cut
    crown += .0015*(np.arange(len(uv))%7>3)*np.repeat(strength,7)
    crown += .026-crown.max()
    centre = outline*(shoulder-.125*damage[:,None])
    blocks = [np.column_stack((centre[:,0],crown,centre[:,1]))]
    occlusion = [1-.79*cut-.21*damage]
    grid = np.arange(49).reshape(7,7)
    rim = np.r_[grid[0,:-1],grid[:-1,-1],grid[-1,:0:-1],grid[:0:-1,0]]
    # Each side uses the crown's very same perimeter vertices, including both
    # lips of the fissure. No secondary crack surface at grazing angles.
    for size,y,scar,shade in ((.976,.004,.075,.82),(1.,-.016,.038,.55),(.927,-.075,.008,.36)):
        edge = outline[rim]*(size-scar*damage[rim,None])
        h = np.full(len(rim),y)
        if y>-.075:
            h -= .012*damage[rim]+.004*cut[rim]
            h += .0014*np.sin(10*edge[:,0]+3*edge[:,1])
        blocks.append(np.column_stack((edge[:,0],h,edge[:,1])))
        occlusion.append(1-.71*cut[rim]*shade-.16*damage[rim])

    points = np.vstack((*blocks, [0,-.075,0]))
    for axis,width in ((0,.30),(2,.26)):
        col = points[:,axis]
        col[:] = width*((col-col.min())/np.ptp(col)-.5)
    faces = []
    for j in range(6):
        for i in range(6):
            a = j*7+i
            # Alternate diagonals across the undulating crown.
            if (i+j)%2:
                faces.extend(((a,a+7,a+1),(a+1,a+7,a+8)))
            else:
                faces.extend(((a,a+7,a+8),(a,a+8,a+1)))
    top = rim
    for k in range(3):
        foot = 49+len(rim)*k+np.arange(len(rim))
        for a,b,c,d in zip(top,np.roll(top,-1),foot,np.roll(foot,-1)):
            faces.extend(((a,b,c),(b,d,c)))
        top = foot
    faces.extend((a,b,len(points)-1) for a,b in zip(top,np.roll(top,-1)))

    tex = points[:,::2].copy()
    tex += unit(tex)*np.maximum(.017-points[:,1:2],0) + r.random(2)*3
    exposure = np.interp(points[:,1],[-.075,-.016,.004,.017,.026],[.28,.5,.8,.968,1.])
    tone = exposure*np.concatenate((*occlusion,[1]))*r.uniform(.95,1.055,len(points))
    s.add(points,tex,np.asarray(faces),STONE,tone[:,None]*A(*tint))
    return s


def verify(file):
    """Recheck the compressed mesh after position quantisation and face filtering."""
    data = file.read_bytes()
    n,f,g,size,packed,*bounds = struct.unpack_from('<5I6f',data,4)
    assert data[:4]==b'SPRP' and len(data)==packed+48
    assert np.allclose(bounds,[-.15,-.075,-.13,.15,.026,.13],atol=1e-7,rtol=0)
    raw = zlib.decompress(data[48:])
    assert len(raw)==size and g==1 and struct.unpack_from('<2I',raw,len(raw)-8)==(STONE,f)
    q = np.frombuffer(raw,'<u2',3*n).reshape(3,n).T.cumsum(0)%65536
    tri = np.frombuffer(raw,'<i4',3*f,20*n).reshape(3,f).T.cumsum(0)
    assert tri.min()>=0 and tri.max()<n and f==2*n-4
    edges = np.concatenate((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]))
    links = set(map(tuple,edges))
    assert len(links)==3*f and all((b,a) in links for a,b in links)
    a,b,c = q[tri].transpose(1,0,2).astype(float)
    normal = np.cross(b-a,c-a)
    assert np.all(normal[:72,1]>0) and np.all(normal[-24:,1]<0)
    radial = (a+b+c)[:,::2]-3*32767.5
    assert np.all((normal[:,::2]*radial).sum(axis=1)[72:-24]>0)
    assert np.all(np.linalg.norm(normal,axis=1)>0)


if __name__ == '__main__':
    dest = Path(sys.argv[1]) if len(sys.argv)>1 else (
        Path(__file__).resolve().parents[2]/'unreal/Strand/Saved/Scenery/SettsDelivery')
    dest.mkdir(parents=True,exist_ok=True)
    for key in sys.argv[2:] or STONES:
        sett(key).save(dest,key)
        verify(dest/(key+'.sprop'))
