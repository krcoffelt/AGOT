"""Unfinished curtain. Run python -B tools/battlefield/wall_works.py OUTPUT_DIR.
Uses the live wall_a.sprop for the complete foot, vaults, walkway and low parapet.
The work face is local -Z, matching works.py. Units are metres, Y up.
"""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from pieces import A, Piece, STONE, WOOD, heading

BASE = Path(__file__).resolve().parents[2] / "unreal/Strand/Art/Town/wall_a.sprop"


def decode(path):
    raw = path.read_bytes()
    assert raw[:4] == b'SPRP'
    n, m, k, size, packed, *bounds = struct.unpack_from('<5I6f', raw, 4)
    data = zlib.decompress(raw[48:])
    assert len(raw) == packed+48 and len(data) == size == n*20+m*12+k*8
    def cols(offset, fmt, count=n, width=3):
        return np.frombuffer(data, fmt, width*count, offset).reshape(width, count).T
    lo, hi = np.array(bounds).reshape(2, 3)
    p = lo+cols(0,'<u2').cumsum(0,dtype=np.uint16)*(hi-lo)/65535
    normal = cols(6*n,'i1')/127.
    uv = cols(9*n,'<i4',n,2).cumsum(0)/2048.
    tone = cols(17*n,'u1')/127.5
    tri = cols(20*n,'<i4',m).cumsum(0)
    slots = np.frombuffer(data,'<u4',2*k,20*n+12*m).reshape(k,2)
    assert slots[:,1].sum()==m and tri.min()>=0 and tri.max()<n
    return p, normal, uv, tone, tri, slots


def wall_works():
    s = Piece(7113)
    p, normal, uv, tone, tri, slots = decode(BASE)
    assert slots.tolist() == [[STONE, len(tri)]]
    # tumbleton.merlons appends whole 6-face blocks with a 5 x 5 grid per face.
    # Remove by block so there are no open cuts or hidden fragments on the deck.
    end = len(p)
    while end>=150 and p[end-150:end,1].min()>7.10:
        end -= 150
    assert 6*150 <= len(p)-end <= 24*150 and 7.14 < p[:end,1].max() < 7.2
    assert np.all((tri<end).all(1) | (tri>=end).all(1))
    foot = tri[(tri<end).all(1)]
    s.parts.append((p[:end],normal[:end],uv[:end],tone[:end],foot,STONE))
    s.n = len(foot)
    # Successive lifts end at different headers. An unfinished slit at the tall
    # end and the toothed ends of the beds are visible from the field.
    r = s.r
    def bed(left,right,bottom,high):
        count = max(1, round((right-left)/.72))
        lengths = r.uniform(.66,1.27,count)
        widths = lengths*(right-left)/sum(lengths)
        for width in widths:
            x = left+width*.5
            s.block((x,bottom+high/2,-.92+r.uniform(-.02,.02)),
                    (width*.5-.004,high*.5,.266+r.uniform(-.012,.03)),
                    heading(r.uniform(-.02,.02)),wear=.038,fine=5,
                    tone=A(1,.97,.88)*r.uniform(.79,1.19))
            left += width

    for j,runs in enumerate((
        [(-6.07,2.12),(4.31,6.06)],
        [(-6.07,-4.82),(-4.54,.85),(5.03,6.06)],
        [(-6.06,-4.82),(-4.54,-.56)],
        [(-6.06,-4.82),(-4.54,-2.38)])):
        for a,b in runs:
            bed(a,b,7.129+j*.248,.25)
    # Chippings and roughly squared stock on the shallow parts of the wall.
    for x,y in ((-1.96,7.873),(-1.46,7.873),(-.18,7.625),(.39,7.625),
                (1.13,7.377),(1.71,7.377),(3.83,7.135),(4.68,7.377)):
        s.block((x,y+.082,-.927),(.19,.094,.172),heading(r.uniform(-.31,.31)),
                wear=.051,fine=5,tone=A(.98,.91,.82)*r.uniform(.84,1.22))
    for a,b,y in ((-1.13,-.78,7.873),(2.25,3.53,7.135),(-4.12,-2.65,8.121)):
        for x in np.arange(a,b,.154):
            s.block((x,y+.023,r.uniform(-1.024,-.83)),(.071,.04,.061),
                    heading(r.uniform(-1,1)),wear=.031,fine=4)
    # The masons' line continues the top bed across the unfinished length.
    # Keep the entire walkway from z=-.55 inwards free for the defenders.
    for x,bottom in ((-2.58,7.49),(4.83,7.13)):
        s.bar([(x,bottom,-1.23),(x,8.29,-1.23)],.074,.087,WOOD,
              up=(0,0,1),sides=6,square=3,tone=.74)
        for y in (8.143,8.161,8.179):
            s.lathe([(.065,-.009),(.067,.009)],WOOD,A(1.25,1.13,.83),10,(x,y,-1.23))
        s.block((x,bottom+.088,-1.126),(.064,.058,.174),wear=.009,slot=WOOD,tone=.62)
    s.bar([(-2.58,8.16,-1.255),(1.125,8.125,-1.255),(4.83,8.16,-1.255)],
          .016,.016,WOOD,up=(0,1,0),sides=5,tone=A(1.24,1.09,.86))
    return s,end,len(foot)


if __name__=='__main__':
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    wall,n,m = wall_works()
    wall.save(str(folder),'wall_works')
    result = decode(folder/'wall_works.sprop')
    p = result[0]
    assert np.all(np.isfinite(p)) and p[n:,2].max()<-.55
    assert np.array_equal(result[4][:m],wall.parts[0][4])
    assert np.abs(p[:n]-wall.parts[0][0]).max()<.00014
    print('Retained',n,'vertices and',m,'triangles. Bounds',p.min(0),p.max(0))
