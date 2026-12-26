"""Four civilian bodies for the native archer skeleton. No head or held gear.
python -B tools/faces/townsfolk.py
One M_CastFabric draw each, T_HeroCloth atlas. Rest pose in StrandSeat.h.
"""
from pathlib import Path
import struct
import numpy as np
from smesh import DATA,read,write,merge

DATA=Path(DATA).resolve()
OUT=DATA.parents[1]/'Saved/Scenery/WalkerDelivery'
X,Y,Z=np.eye(3)
TAU=np.pi*2
ARM=np.array([[.195,1.445,-.005],[.35929313,1.2184327,-.02],[.49083725,1.0131373,.015]])
SKIN=np.array([.932,.50,.317])
BELT=np.array([.167,.078,.036])
FLAX=np.array([.882,.804,.686])
# Madder, woad, russet and lichen. Packed values are linear multipliers of linen.
LOOKS=[
    ('baker',.605,[.377,.108,.068],[.577,.407,.246],[.138,.106,.086]),
    ('dyer',.267,[.105,.222,.308],[.183,.127,.083],[.083,.102,.133]),
    ('carter',.693,[.496,.296,.119],[.261,.10,.052],[.181,.149,.102]),
    ('gardener',.31,[.187,.258,.141],[.32,.21,.148],[.105,.076,.059]),
]


def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-10)


def soft(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)


def dye(c):
    return -(1+np.clip(np.rint(c*255),1,255).astype(int)@[65536,256,1])


def cloth_uv(uv):
    # Inset from neighboring atlas cells at every edge.
    return np.asarray(uv)*[.224,.224]+[.013,.263]


def legs(trouser,leather):
    """Take only whole islands of trousers, boot leather, soles and heels.
    The source wardrobe already has the correct 17-joint mapping and bind pose.
    """
    for name in ('CastH03_cloth','CastH03_hide'):
        v,f=read(name)
        if name.endswith('hide'):
            sel=np.isin(v[:,8],[9,10,15,16])
            color=leather
        else:
            # Flood from knee-weighted points. The long archer coat also has
            # thigh weights but never shares topology with the trousers.
            sel=np.isin(v[:,8],[9,15])
            while True:
                old=sel.sum()
                sel[f[sel[f].any(1)]]=True
                if old==sel.sum():break
            color=trouser
        assert np.all(sel[f].all(1)==sel[f].any(1))
        q=v[sel].copy()
        assert np.max(abs(q[:,0]))<.21 and q[:,1].max()<.87
        q[:,6:8]=cloth_uv((q[:,6:8]-q[:,6:8].min(0))/np.ptp(q[:,6:8],axis=0))
        k=np.where(q[:,1]<.027,.41,np.where(q[:,1]<.151,.79,1))
        q[:,16]=dye(k[:,None]*color)
        yield q,(np.cumsum(sel)-1)[f[sel[f[:,0]]]]


def drape(p):
    x,y,z=p.T
    # Move each half of the skirt with its own thigh and soften the centre seam.
    hip=soft((1.001-y)/.261)*.875
    left=soft(.5+x/.143)
    ribs=soft((y-1.091)/.255)
    waist=soft((y-.969)/.174)*(1-ribs)
    neck=soft((y-1.405)/.116)*.57
    return {0:1-hip-waist-ribs,1:waist,2:ribs-neck,3:neck,8:hip*left,14:hip*(1-left)}


def panel(parts,p,c,weights,reverse=False):
    """Fit UVs and smooth normals to one continuous grid."""
    m,n=p.shape[:2]
    i=(np.arange(m-1)[:,None]*n+np.arange(n-1)).ravel()
    f=np.r_[np.c_[i,i+1,i+n],np.c_[i+1,i+n+1,i+n]]
    if reverse:f=f[:,::-1]
    v=np.zeros((n*m,17),np.float32)
    v[:,:3]=p.reshape(-1,3)
    a,b,d=v[f,:3].transpose(1,0,2)
    normal=np.cross(b-a,d-a)
    for j in range(3):np.add.at(v[:,3:6],f[:,j],normal)
    if np.allclose(p[:,0],p[:,-1]):
        nn=v[:,3:6].reshape(m,n,3)
        nn[:,0]+=nn[:,-1]
        nn[:,-1]=nn[:,0]
    v[:,3:6]=unit(v[:,3:6])
    uv=np.stack(np.meshgrid(np.linspace(0,1,n),np.linspace(0,1,m)),2)
    v[:,6:8]=cloth_uv(uv.reshape(-1,2))
    v[:,16]=dye(np.broadcast_to(c,p.shape).reshape(-1,3))
    w=np.zeros((len(v),17))
    for j,amount in weights(v[:,:3]).items():w[:,j]=amount
    ids=np.argsort(-w,axis=1)[:,:4]
    vals=np.maximum(0,np.take_along_axis(w,ids,axis=1))
    v[:,12:16]=vals/vals.sum(1,keepdims=True)
    v[:,8:12]=np.where(vals>0,ids,0)
    parts.append((v,f))


def sweep(parts,path,width,depth,tone,weights,up=Z,n=12,fold=0):
    path=np.array(path)
    tang=unit(np.gradient(path,axis=0))
    side=unit(np.cross(up,tang))
    axis=np.cross(tang,side)
    a=np.linspace(0,TAU,n+1)[None,:]
    t=np.linspace(0,1,len(path))[:,None]
    ripple=np.sin(7*a+3*t)+.5*np.sin(10*a-5*t)+.42*np.cos(25*t-3*a)
    u=(np.broadcast_to(width,len(path))[:,None]*np.cos(a))[...,None]
    v=(np.broadcast_to(depth,len(path))[:,None]*np.sin(a))[...,None]
    p=path[:,None]+(side[:,None]*u+axis[:,None]*v)*(1+fold*ripple[...,None])
    panel(parts,p,tone*(1+fold*ripple[...,None]),weights)


def garment(parts,i,hem,wool,trim):
    # Build the hem, hip fullness, belted waist, chest and sloping shoulders as
    # a single surface. A second panel follows the pleats over the front only.
    h=[hem,.811,.92,1.023,1.068,1.091,1.178,1.344,1.42,1.461,1.498,1.514]
    gown=i in (1,3)
    width=[.333 if gown else .243,.214,.195,.151,.144,.168,.166,.192,.195,.148,.096,.075]
    if gown:
        width[3:9]=[.139,.129,.138,.145,.177,.178]
    z=[.246 if gown else .181,.174,.147,.114,.112,.129,.125,.147,.111,.094,.083,.074]

    def fabric(a,y):
        f=.67*np.sin(14*a+1.6*y+i)+.43*np.sin(23*a-4*y)+.32*np.cos(55*y+5*a)
        y=y+.009*np.cos(5*a+i)*soft((.9-y)/.23)
        loose=(.008+.011*soft((.91-y)/.34))*(1-.82*np.exp(-((y-1.05)/.058)**2))
        r=loose*f
        p=np.stack([(np.interp(y,h,width)+r)*np.sin(a),y,
                    (np.interp(y,h,z)+r)*np.cos(a)+.008*np.sin(5*y)],2)
        return p,(.951+.066*f-.24*soft((hem+.103-y)/.12))[...,None]

    a,y=np.meshgrid(np.linspace(-np.pi,np.pi,53),np.unique(np.r_[h,np.linspace(hem,1.508,32)]))
    p,value=fabric(a,y)
    panel(parts,p,value*wool,drape)
    for bottom,top,tone,extra in [(hem,hem+.029,trim*.82,.003),(1.02,1.078,BELT,.012),
                                 (1.475,1.515,trim,.003)]:
        a,y=np.meshgrid(a[0],np.linspace(bottom,top,6))
        p,value=fabric(a,y)
        p+=extra*np.stack([np.sin(a),a*0,np.cos(a)],2)
        panel(parts,p,value*tone,drape)
    # Folded apron strings, a pouch, cross-lacing and a leather tongue.
    if i in (0,3):
        a,y=np.meshgrid(np.linspace(-1.009,1.009,28),np.linspace(hem+.036,1.027,24))
        p,value=fabric(a,y)
        p[...,2]+=.013+.009*soft((.93-y)/.24)
        p[...,1]+=.006*np.cos(5*a)*soft((.84-y)/.21)
        value[:,[0,1,-1,-2]]*=.72
        panel(parts,p,value*(FLAX if i==0 else trim),drape)
    for j in range(4):
        for side in (-1,1):
            y=np.linspace(1.303+j*.033,1.345+j*.033,6)
            x=np.linspace(-.027*side,.027*side,6)
            surface,_=fabric((x/.214)[:,None],y[:,None])
            sweep(parts,surface[:,0]+.01*Z,.0038,.0038,trim*1.21,drape,n=6)
    sign=-1 if i%2 else 1
    sweep(parts,[[sign*.153,.859,.131],[sign*.152,.879,.135],[sign*.15,.943,.147],
                 [sign*.148,.983,.139],[sign*.129,1.012,.087],[sign*.115,1.064,.069]],
          [.016,.052,.064,.055,.033,.021],[.012,.024,.041,.037,.021,.014],BELT*1.24,drape)
    sweep(parts,[[sign*.148,.966,.15],[sign*.15,.98,.144],[sign*.129,1.012,.104]],
          [.057,.056,.037],[.034,.04,.022],BELT*.72,drape)
    for sign in (-1,1):
        sweep(parts,[[sign*.032,1.02,.121],[sign*.032,1.075,.122]],
              .006,.006,np.array([.64,.42,.18]),drape,n=8)
        sweep(parts,[[-.035,1.047+sign*.026,.122],[.035,1.047+sign*.026,.122]],
              .006,.006,np.array([.64,.42,.18]),drape,n=8)
    if i in (1,3,2):
        # Hood folded down around the shoulders, below the separately drawn head.
        a,t=np.meshgrid(np.linspace(-np.pi,np.pi,53),np.linspace(0,1,18))
        back=(1-np.cos(a))*.5
        r=np.interp(t,[0,.22,.38,.52,.72,.9,1],[.222,.193,.16,.137,.111,.098,.072])
        r+=.009*np.sin(31*t+3*a)+.009*np.sin(7*a+t*4)
        y=1.339+.195*t-.127*back**3*(1-t)**2+.046*np.sin(a)**2*(1-t)
        if i==2:
            y=1.443+.08*t-.069*(1-t)*np.cos(a)**2
            r*=.84
        elif i==1:
            y-=.095*(1-t)*np.maximum(0,np.cos(a))**4
        z=(.833+.13*back)*r*np.cos(a)-.009-.017*back
        p=np.stack([r*np.sin(a),y,z],2)
        tone=trim if i==1 else np.array([.302,.084,.042]) if i==2 else np.array([.26,.201,.117])
        panel(parts,p,tone*(.92+.17*np.cos(31*t+3*a))[...,None],drape)
        panel(parts,p[:2]+np.stack([.003*np.sin(a[:2]),t[:2]*0,.003*np.cos(a[:2])],2),
              FLAX*.53,drape)


def arms(parts,i,sign,wool,trim):
    j=5 if sign>0 else 11
    a,b,c=ARM*[sign,1,1]
    axis=unit(c-b)
    def weights(p):
        shoulder=soft(((p-a)@unit(b-a)+.088)/.175)
        elbow=soft(((p-b)@axis+.075)/.15)
        hand=soft(((p-c)@axis+.036)/.062)
        return {2:1-shoulder,j:shoulder-elbow,j+1:elbow-hand,j+2:hand}
    # Raised and loose cuffs use different blouse fullnesses with a continuous
    # forearm underneath, instead of hiding the seam with a combat bracer.
    rolled=i in (0,2)
    sleeve=trim if i in (1,2) else wool
    s=np.linspace(-.101,.359 if rolled else .515,32)
    ctrl=np.stack([a-.101*sign*X+.008*Y,a-.053*sign*X-.004*Y,
                   a-.019*sign*X-.024*Y,a+.033*sign*X-.069*Y,b,c])
    p=np.stack([np.interp(s,[-.101,-.053,0,.083,.281,.545],row) for row in ctrl.T],1)
    p[1:-1]=.25*p[:-2]+.5*p[1:-1]+.25*p[2:]
    w=np.interp(s,[-.101,-.05,0,.121,.237,.282,.343,.455,.49,.515],
                [.034,.059,.064,.060,.051,.056,.061,.047,.042,.032])
    sweep(parts,p,w,w*1.03,sleeve,weights,n=21,fold=.065)
    cuff=np.linspace(-.023,.019,6)[:,None]*axis+p[-1]
    size=.063 if rolled else .039
    sweep(parts,cuff,size*np.array([.98,1.07,1.02,1.084,1.07,.96]),size,
          FLAX*.81 if rolled else trim,weights,n=18,fold=.018)
    fore=np.linspace(.015,.259,14)
    width=np.interp(fore,[0,.095,.174,.224,.259],[.036,.043,.036,.029,.027])
    sweep(parts,b+fore[:,None]*axis,width,width*.94,SKIN,weights,n=14)
    # Individual relaxed fingers and thumb. All digits follow the wrist joint
    # because the native archer has no phalanx palette.
    palm=lambda p:{j+2:1}
    lateral=unit(np.cross(Z,axis))*sign
    across=unit(np.cross(axis,lateral))*sign
    palm_p=c+np.array([-.011,.025,.047,.079,.093,.105])[:,None]*axis
    sweep(parts,palm_p,[.027,.029,.025,.022,.019,.009],
          [.03,.039,.046,.045,.04,.03],SKIN,weights,up=across,n=15)
    for k in range(4):
        root=c+axis*.082+across*((1.5-k)*.02)
        length=[.079,.087,.082,.065][k]
        t=np.array([0,.23,.49,.72,.89,.975,1])
        curve=root+length*t[:,None]*axis-.031*t[:,None]**2*lateral
        curve+=across*(1.5-k)*.004*t[:,None]
        d=np.array([.011,.011,.0095,.0088,.0083,.006,.002])
        sweep(parts,curve,d,d*.91,SKIN*(1-.027*k),palm,n=8)
    thumb=c+axis*.028+across*.024
    sweep(parts,[thumb,thumb+.019*axis+.022*across-.009*lateral,
                 thumb+.046*axis+.03*across-.019*lateral,
                 thumb+.062*axis+.03*across-.026*lateral,
                 thumb+.066*axis+.029*across-.027*lateral],
          [.019,.017,.013,.011,.003],[.019,.017,.013,.011,.003],SKIN,palm,n=10)


def headwear(parts,i):
    if i==1:return
    bind=lambda p:{4:1}
    a,t=np.meshgrid(np.linspace(-np.pi,np.pi,45),np.linspace(0,1,17))
    rear=.5-.5*np.cos(a)
    y=1.715-.083*rear+.01*np.cos(2*a)
    tone=[FLAX*.81,FLAX,np.array([.329,.192,.093]),FLAX*.91][i]
    r=np.interp(t,[0,.11,.24,.38,.62,.83,1],[.948,1,1.01,1.083,1.019,.633,.01])
    y=y+(1.845-y)*t
    x=.115*r*np.sin(a)-.018*t*t
    z=.129*r*np.cos(a)-.006-.026*t
    if i==2:
        r=np.interp(t,[0,.15,.26,.351,.74,.94,1],[1,1.012,1,.936,.802,.633,.005])
        y=1.704+.011*np.cos(a)+.116*t
        x=.117*r*np.sin(a)
        z=.133*r*np.cos(a)-.006
        b,f=np.meshgrid(a[0],np.linspace(0,1,7))
        brim=np.stack([(.093+f*.104)*np.sin(b),1.735-.028*f+.011*np.sin(2*b)*f,
                       (.116+.108*f)*np.cos(b)-.01],2)
        panel(parts,brim,tone*.86,bind,True)
    if i==3:
        # Veil follows the skull at the crown and the shoulders at the hem.
        b,f=np.meshgrid(np.linspace(.977,TAU-.977,43),np.linspace(0,1,16))
        radius=.124+.064*f*f+.009*f*np.sin(13*b+3*f)
        veil=np.stack([radius*np.sin(b),1.741-.342*f+.074*f*np.cos(b),
                       radius*np.cos(b)-.032-.068*f],2)
        panel(parts,veil,tone*.85,lambda p:{4:soft((p[:,1]-1.454)/.141),
                              2:1-soft((p[:,1]-1.454)/.141)},True)
    ripple=.0045*np.sin(12*a+2*t)*np.sin(np.pi*t)
    p=np.stack([x+ripple*np.sin(a),y,z+ripple*np.cos(a)],2)
    panel(parts,p,tone*(.94+.085*np.cos(12*a+2*t))[...,None],bind)
    strip=p[:4]+.004*np.stack([np.sin(a[:4]),t[:4]*0,np.cos(a[:4])],2)
    panel(parts,strip,tone*(.54 if i==2 else .8),bind)


def build(i):
    name,hem,wool,trim,trouser=LOOKS[i]
    parts=list(legs(np.array(trouser),BELT*(.55+i*.113)))
    garment(parts,i,hem,np.array(wool),np.array(trim))
    for sign in (-1,1):arms(parts,i,sign,np.array(wool),np.array(trim))
    headwear(parts,i)
    return merge(*parts)


def verify(v,f):
    assert np.isfinite(v).all() and f.min()>=0 and f.max()<len(v)
    assert np.allclose(v[:,12:16].sum(1),1,atol=1e-5) and v[:,12:16].min()>=0
    assert set(np.unique(v[:,8:12]))|{4}==set(range(17))
    assert np.linalg.norm(v[:,3:6],axis=1).min()>.95
    assert np.all((v[:,6]>0)&(v[:,6]<.25)&(v[:,7]>.25)&(v[:,7]<.5))
    for joint in (7,13,10,16):assert sum(v[:,8]==joint)>100
    assert (v[:,16]<0).all() and v[:,16].min()>=-16777216
    a,b,c=v[f,:3].transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    assert np.all(area>1e-11)
    # Exercise actual native matrices rather than just checking joint IDs.
    raw=(DATA/'wardens_archer.sanim').read_bytes()
    magic,joints,count,rows=struct.unpack_from('<4sIII',raw)
    assert magic==b'SANM' and joints==17
    matrices=np.frombuffer(raw,'<f4',offset=16+28*count).reshape(rows,joints,3,4)
    clips=[struct.unpack_from('<16sIIf',raw,16+28*i) for i in range(count)]
    hom=np.c_[v[:,:3],np.ones(len(v),dtype=np.float32)]
    checked=0
    for key,lo,hi,seconds in clips:
        if key.rstrip(b'\0') not in (b'Idle',b'Walk',b'Run'):continue
        for r in range(lo,hi+1):
            m=matrices[r][v[:,8:12].astype(int)]
            q=np.einsum('nasd,nd,na->ns',m,hom,v[:,12:16])
            assert np.isfinite(q).all() and np.max(abs(q))<2.5
            checked+=1
    return checked


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    for i,look in enumerate(LOOKS):
        v,f=build(i)
        checked=verify(v,f)
        path=str(OUT/f'walker_{i}')
        write(path,v,f)
        a,b=read(path)
        assert np.array_equal(a,v) and np.array_equal(b,f)
        print(i,look[0],len(v),len(f),'poses',checked,v[:,:3].min(0),v[:,:3].max(0))


if __name__=='__main__':
    main()
