"""Ordinary field shelters for the Tumbleton camp, in metres, Y up and +Z entrance.
Run with Python and NumPy: python camp_secondary.py OUTPUT_DIRECTORY
Keep the tent names and centre pivots used by StrandPlanCamp.h.
"""
from pathlib import Path
import sys
import struct
import zlib

import numpy as np

from pieces import A, Piece, CLOTH, IRON, step, unit
from camp_details import _canvas, _guy, lash, rope, stitches, groundsheet, X, Z, UP

# Kettle smoke and bleached repairs give ordinary rank tents a different value
# from the lighter ridge_canvas and the commander's green and linen pavilion.
FLAX = A(.711, .619, .493)
TAPE = A(.464, .334, .209)


def tie(s, p, sign, anchor):
    """Twice around a gathered door leaf, with the two uneven tails hanging free."""
    a = np.linspace(0,4*np.pi,58)
    turn = np.stack([.057*np.cos(a),.003*a-.02,.078*np.sin(a)],1)
    rope(s, turn+p, .019, TAPE, UP)
    knot = p+Z*.072
    rope(s, [knot, (knot+anchor)*.5-UP*.033+Z*.035, anchor], .029, TAPE*.91)
    for d in [-1,1]:
        rope(s, [knot,knot+X*(d*.038)-UP*.06,
                 knot+X*(d*.045+.03*sign)-UP*(.24+.055*d)+Z*.035], .014, TAPE, X)


def sleeping_roll(s, p, length):
    """A rolled blanket under the covered half, seen through the entrance."""
    s.bar([p-X*length/2,p+X*length/2],.194,.174,CLOTH,up=UP,
          seg=.029,rough=.009,sides=14,square=2.65,tone=A(.285,.204,.122))
    for d in [-1,1]:
        a=np.linspace(0,2*np.pi,32)
        rope(s,p+d*X*length*.31+np.stack([a*0,.092*np.sin(a),.103*np.cos(a)],1),
             .018,TAPE,X)


def ordinary_ridge():
    """C01 in the field ranks. One partially drawn door, visible ridge and pole pair."""
    s=Piece(362)
    L,W,H=2.30,1.50,1.95
    groundsheet(s,1.39,2.27)
    sleeping_roll(s,A(-.49,.129,1.66),.84)
    s.bar([(0,2.004,-2.49),(.015,1.972,-1.1),(-.016,1.964,.5),(0,2.004,2.49)],
          .078,.075,rough=.005,sides=10,square=2,tone=.57)
    for sign in (-1,1):
        end=Z*sign*(L+.049)
        # One short upright at each end and a single oblique stay. Keep the
        # front stay to the closed side so the entrance remains visible.
        s.bar([end-UP*.056,end+UP*2.067],.078,.081,up=X,rough=.005,
              sides=9,square=2,tone=.68,taper=(1.16,.94))
        lash(s,end+UP*1.937,.055,.055)
        _guy(s,end+UP*1.981,A(-.624,0,sign*1.21))
    for side in (-1,1):
        normal=unit(A(side*1.85,1.5,0))

        def field(z,t):
            # Pull marks fan from individual ground loops. Wider wrinkles run
            # downhill, with the weight concentrated in the last hand of cloth.
            phase=3*z+.16*(1-t)*np.sin(7*z+side)
            slack=np.sin(np.pi*phase)**2
            fold=.036*np.sin(13*phase+t)+.018*np.sin(22*phase-t)
            foot=.049*np.sin(32*z+13*t+side)*t**6
            x=W*t-.104*np.sin(np.pi*t)+(fold-.079*slack)*t*(1-z**8)+foot*(1-z**4)
            ridge=H-.041*(1-z*z)-.124*np.abs(np.sin(3*np.pi*z))**.74
            y=ridge*(1-t)+t*(.084+.071*slack)
            y+=.029*np.sin(7*phase-4*t)*np.sin(np.pi*t)*(1-z**6)
            return np.stack([side*x,y,z*L],2)

        z,t=np.meshgrid(np.linspace(-1,1,109),np.linspace(0,1,31))
        cloth=field(z,t)
        panel=.96+.072*np.cos(3*np.pi*z+side)-.09*t**4
        _canvas(s,cloth,z*L,t*2.42,FLAX*panel[...,None],side<0)
        # Skirt reaches below grade, even with a slight terrain roll.
        u,v=np.meshgrid(z[0],np.linspace(0,1,7))
        skirt=cloth[-1][None]+np.stack([side*v*(.065+.036*np.sin(21*u+4*v)),
                -v*(cloth[-1,:,1]+.061)+.014*np.sin(19*u)*v,np.zeros_like(v)],2)
        _canvas(s,skirt,u*L,v*.23,FLAX*.82,side<0)
        rope(s,cloth[-1],.019,TAPE)
        for j in range(0,109,18):
            seam=cloth[:,j]
            rope(s,seam,.021,TAPE if j in (0,108) else FLAX*.72,Z)
            stitches(s,seam+Z*(.019 if j<108 else -.019),Z,normal)
            if j%36==0 or j==54:
                _guy(s,seam[-1],X*side*.48)
            if side==1:
                p=seam[0]
                rope(s,[p,p+.05*X+UP*.04,A(.043,2.035,p[2]),
                        A(-.037,2.044,p[2]),p-.046*X+.024*UP,p],.018,TAPE,Z)
        for j in (0,108):
            # Leather toggles sit on the front and rear diagonal ties.
            q=cloth[12,j]+normal*.014
            _guy(s,q,A(side*1.29,0,.34 if j else -.34))
            s.bar([q-Z*.074,q+Z*.074],.027,.029,tone=.49,rough=.001,square=2)
        for center,level in ((-.48*side,.67),(.19*side,.4),(.73*side,.84)):
            u,v=np.meshgrid(np.linspace(-.056,.056,11),np.linspace(-.055,.055,11))
            p=field(u+center,v+level)+normal*.009
            _canvas(s,p,u*L,v*2.4,FLAX*s.r.uniform(.69,1.23),side<0)
            for edge in (p[0],p[-1]):
                stitches(s,edge,unit(A(side,-1.25,0)),normal)
            for edge in (p[:,0],p[:,-1]):
                stitches(s,edge,Z,normal)
        u,v=np.meshgrid(np.linspace(0,1,29),np.linspace(.004,1,34))
        for sign in (-1,1):
            # Sew the long diagonal to the exact edge of the roof.
            outer=field(np.full_like(u,sign),v)
            draw=.34*step(.06,.63,v)+.43*np.exp(-((v-.51)/.18)**2)
            gap=draw if sign>0 and side==1 else 0
            x=outer[...,0]*(gap+u*(1-gap))
            y=outer[...,1]-.132*(1-u)*v**4
            z=sign*(L+(1-u)*v*(.043*np.sin(19*u+v*3)+.062*gap))
            z+=sign*.081*np.sin(15*u+5*v+side)*np.sin(np.pi*v)*u*(1-u)
            p=np.stack([x,y,z],2)
            _canvas(s,p,u*W,v*H,FLAX*(.89 if side>0 else .95),side==sign)
            if side>0 or sign>0:
                rope(s,p[:,0],.026,FLAX*.66,Z)
                stitches(s,p[:,1],X,Z*sign)
            if sign>0 and side>0:
                tie(s,p[17,0],1,outer[17,0]+Z*.013)
            # Continue the door hem from the side skirt, hiding the small
            # triangular sliver of daylight under a weighted corner.
            low=p[-1].copy()
            low[:,1]=-.071
            low[:,2]+=sign*.046
            _canvas(s,np.stack([p[-1],low]),u[:2]*W,v[:2]*5,FLAX*.68,side==sign)
    return s


def ordinary_bell():
    """A small plain E22 bell tent with C02's tensioned gores and canvas returns."""
    s=Piece(363)
    radius,eave,peak=1.45,1.34,2.17
    groundsheet(s,1.,1.11)
    sleeping_roll(s,A(.58,.121,.64),.68)
    s.bar([(0,-.063,0),(0,2.267,0)],.083,.082,rough=.004,up=X,
          sides=10,square=2,tone=.64)
    s.lathe([(.144,-.078),(.106,-.046),(.055,.029)],CLOTH,TAPE,18,(0,peak,0))
    s.lathe([(.039,-.04),(.048,.011),(.026,.052),(.004,.088)],IRON,
            A(.56,.43,.31),16,(0,2.24,0))
    for i in range(10):
        def section(u,v,part):
            a=(i+u-.5)*np.pi/5
            sag=np.maximum(0,np.sin(np.pi*u))**.88
            fan=np.sin(13*u+v*2+i)+.45*np.sin(28*u-4*v)
            if part=='roof':
                r=.039+(radius-.039)*v-.081*sag*v
                y=eave+(peak-eave)*(1-v)**1.35-.071*sag*v
                y+=sag*(.021*fan-.041)*np.sin(np.pi*v)
            elif part=='binding':
                r=radius-.081*sag+.024*v+.013*fan*v*sag
                y=eave-.071*sag-v*(.111+.032*sag+.017*fan*sag)
            else:
                r=radius-.087+.305*v**1.7+sag*(.048*fan-.082)
                r+=v**5*sag*(.075*np.sin(33*v+6*u+i)+.035*np.sin(38*u+7*v))
                y=eave+.013-(eave+.069)*v-.071*sag*(1-v)
                y+=.046*np.sin(8*u+15*v)*v**5*sag
            return np.stack([r*np.sin(a),y,r*np.cos(a)],2)

        u,v=np.meshgrid(np.linspace(0,1,25),np.linspace(0,1,29))
        roof=section(u,v,'roof')
        radial=unit(roof[-1,0]*A(1,0,1))
        across=np.cross(UP,radial)
        dye=A(.789,.69,.548)*s.r.uniform(.9,1.06)
        _canvas(s,roof,u*.91,v*1.69,dye,True)
        rope(s,roof[:,0],.018,FLAX*.61,across)
        stitches(s,roof[:,1],across,unit(radial+UP))
        if i:
            wall=section(u,v,'wall')
            shade=.58+.31*step(.05,.27,v)
            _canvas(s,wall,u*.94,v*1.42,dye*shade[...,None],True)
            rope(s,wall[:,0],.019,FLAX*.67,across)
            stitches(s,wall[:,0]+across*.016,across,radial)
            rope(s,wall[-3],.022,TAPE)
        else:
            for side in (-1,1):
                extent=.441-.334*step(0,.53,v)+(.108+.038*side)*v**4
                w=(side+1)*.5-side*u*extent
                flap=section(w,v,'wall')
                flap[...,2]+=.058*u*np.sin(15*u+2*v)*(1-.83*np.exp(-((v-.48)/.12)**2))
                _canvas(s,flap,u*.42,v*1.42,dye*.91,side<0)
                rope(s,flap[:,-1],.021,TAPE,X)
                stitches(s,flap[:,-2],X,Z)
                tie(s,flap[14,-1],side,flap[14,0])
        a,b=np.meshgrid(np.linspace(0,1,32),[0,.15,.35,.71,.88,1])
        valance=section(a,b,'binding')
        _canvas(s,valance,a*.91,b*.16,FLAX*.69,True)
        rope(s,valance[0],.025,TAPE)
        rope(s,valance[-1],.017,FLAX*.73)
        stitches(s,valance[-2],UP,radial)
        _guy(s,roof[-1,0],radial*.647)
    return s


def export(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name,make,radius in [('tent_b',ordinary_ridge,3.7),('tent_c',ordinary_bell,2.25)]:
        p,n,uv,c,f,_=make().save(str(folder),name)
        assert all(np.isfinite(a).all() for a in (p,n,uv,c))
        reach=np.hypot(p[:,0],p[:,2]).max()
        assert reach<radius and p[:,1].min()<0
        data=(folder/(name+'.sprop')).read_bytes()
        v,t,m,length,size=struct.unpack('<5I',data[4:24])
        assert data[:4]==b'SPRP' and len(data)==48+size and t==len(f)
        body=zlib.decompress(data[48:])
        assert len(body)==length==20*v+12*t+8*m
        decoded=np.frombuffer(body,'<i4',3*t,20*v).reshape(3,t).cumsum(1).T
        assert np.array_equal(decoded,f) and decoded.min()>=0 and decoded.max()<v
        print(name,'min',p.min(0).round(4),'max',p.max(0).round(4),'reach',round(reach,4))


if __name__=='__main__':
    export(Path(sys.argv[1]))
