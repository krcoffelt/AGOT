"""Saddle-mounted double reins, neck band, keepers and fittings. Metres, Y up."""
import numpy as np
import struct
if __package__:
    from .close_weapons import Weapon,unit,HIDE,BRASS,IRON,TAU,gauntlet,vambrace,data
else:
    from close_weapons import Weapon,unit,HIDE,BRASS,IRON,TAU,gauntlet,vambrace,data

UP=np.array([0.,1.,0.])
X=np.array([1.,0.,0.])
Z=np.array([0.,0.,1.])

def strap(mesh,line,width,thick,side,material):
    d=unit(np.gradient(line,axis=0))
    v=unit(np.cross(d,side))
    u=unit(np.cross(v,d))
    ring=[(-.89,1),(.89,1),(1,.58),(1,-.58),(.89,-1),(-.89,-1),(-1,-.58),(-1,.58),(-.89,1)]
    for (a,b),(c,e) in zip(ring,ring[1:]):
        strip=[line+u*i*width*.5+v*j*thick*.5 for i,j in [(a,b),(c,e)]]
        # Don't squeeze a metre of grain into the thickness of the leather.
        span=min(.47,width*.73)
        uv=np.stack(np.meshgrid([.5-span,.5+span],np.linspace(.008,.992,len(line))),-1)
        mesh.panel(np.stack(strip,axis=1),np.mean(u*(a+c)+v*(b+e),axis=0),material,uv)

def ring(mesh,center,axis,radius,gauge):
    a=np.linspace(0,TAU,41)[:,None]
    u=unit(np.cross(axis,X))
    v=np.cross(axis,u)
    radial=np.cos(a)*u+np.sin(a)*v
    b=np.linspace(0,TAU,13)[:,None]
    normal=np.cos(b)*radial[:,None]+np.sin(b)*axis
    mesh.panel(center+radius*radial[:,None]+gauge*normal,normal,BRASS)

def build(path,kind,seat):
    m=Weapon(seat)
    reins=Weapon(0)
    r=1 if kind=='pale' else 1.39/1.18
    # Curved leather collar. Set the lowest points into the hide.
    a=np.linspace(-1.56,1.56,81)
    band=np.stack([(.725-.15*np.sin(a)**6)*np.sin(a),-.095-.69*(1-np.cos(a)),np.full_like(a,2.99)],1)*r
    strap(m,band,.213*r,.032,Z,HIDE)
    for edge in [-1,1]:
        strap(m,band+edge*.086*r*Z,.012,.039,Z,BRASS)
    for angle in [-.92,-.63,-.42,-.2,0,.2,.42,.63,.92]:
        u=unit(np.sin(angle)*X+np.cos(angle)*UP)
        c=np.array([(.725-.15*np.sin(angle)**6)*np.sin(angle),-.095-.69*(1-np.cos(angle)),2.99])*r
        m.lathe(c,u,[(.01,.042),(.026,.043),(.042,.028),(.05,.002)],BRASS,16)
    for side in [-1,1]:
        # A drop of slack in the reins, pinned outboard of the spines.
        center=np.array([side*.936,.207,2.99])*r
        ring(m,center,unit(Z-.26*UP),.119*r,.021)
        t=np.linspace(0,1,27)[:,None]
        # Keep the takeoff clear of the outer horn even when looking
        # down a bank. A braced leather fork buckles to the neck band.
        for high in (False,True):
            a=.81 if high else 1.43
            anchor=np.array([side*(.725-.15*np.sin(a)**6)*np.sin(a),
                             -.095-.69*(1-np.cos(a)),2.99])*r
            lug=center-.114*r*(side*X if high else UP)
            direction=unit(lug-anchor)
            strap(m,anchor+(lug-anchor)*t,.106*r,.045*r,Z,HIDE)
            for z in (-.038,.038):
                strap(m,anchor+(lug-anchor)*t+z*r*Z,.006*r,.047*r,Z,BRASS)
            for y in (.055,.132):
                m.lathe(lug-y*r*direction,direction,
                        [(-.011,.049),(-.007,.062),(.007,.062),(.011,.049)],BRASS,24,.47,Z)
            m.lathe(lug,Z,[(-.047,.004),(-.040,.03),(-.021,.038),(.038,.032)],IRON,22)
            m.lathe(lug,Z,[(-.054,.004),(-.051,.014),(-.040,.018)],BRASS,16)
        start=np.array([side*.32,.94,1.02])
        end=center+.108*r*UP
        line=start+(end-start)*t+np.sin(t*np.pi)*(.39*side*X-.1*UP)
        # A joint at each centreline sample drives both the leather and edging.
        # In first person the first sample sits at the top of the rider's grip.
        base=0 if side<0 else len(line)
        first=len(reins.vertices)
        strap(reins,line,.044,.014,X,HIDE)
        for sign in [-1,1]:
            strap(reins,line+sign*.017*X,.002,.016,X,BRASS)
        for strip in reins.vertices[first:]:
            strip[:,8]=np.repeat(base+np.arange(len(line)),2)
        for j in (3,10,15,22,25):
            c=line[j]
            n=unit(line[j+1]-line[j-1])
            reins.joint=base+j
            reins.lathe(c,n,[(-.017,.026),(-.011,.030),(.010,.030),(.016,.026)],BRASS,20,.45,X)
        m.lathe(end,Z,[(-.028,.035),(-.012,.046),(.018,.043),(.035,.012)],IRON,16)

    if __package__:
        from .bake_unreal import mesh_file
    else:
        from bake_unreal import mesh_file
    mesh_file(path,data(m))
    mesh_file(path.with_name(path.name.replace('_tack.','_reins.')),data(reins))
    for sign,key in [(-1,'left'),(1,'right')]:
        rider_grip(path.parent,key,sign)


def rider_grip(folder,key,side):
    if __package__:
        from . import finger_rig
        from .bake_unreal import mesh_file
    else:
        import finger_rig
        from bake_unreal import mesh_file
    # Origin is the harness takeoff point. The same animated point drives
    # the handle, the wrist, and the first particle of the leather strap.
    m=Weapon(0)
    axis=unit(UP+.32*Z-.27*side*X)
    center=-.071*axis
    # The palm is constructed in the plane perpendicular to the grip.
    # Project the wrist into that plane, then overlap both sleeves at the joint.
    back=np.array([.037*side,-.028,-.091])
    back=unit(back-axis*np.dot(back,axis))
    wrist=center+.092*back
    elbow=wrist+np.array([.108*side,-.185,-.25])
    vambrace(m,elbow,wrist,-side)
    # Overlapping elbow cop and quilted upper sleeve continue beyond the
    # lower corners of the view during hard turns on either side.
    arm=unit(np.array([-.155*side,.055,-.58]))
    m.lathe(elbow,arm,[(-.073,.008),(-.063,.046),(-.031,.072),(.004,.075),
                       (.038,.071),(.052,.066),(.054,.035)],IRON,40)
    for pos in (-.022,.036):
        m.lathe(elbow+pos*arm,arm,[(-.007,.069),(-.004,.077),(.004,.077),(.007,.068)],BRASS,36)
    folds=[(.011,.052),(.034,.065)]
    for j in range(11):
        length=.055+.035*j
        radius=.069+.0014*j
        folds.extend([(length,radius),(length+.007,radius+.0035),
                      (length+.021,radius+.002),(length+.026,radius-.001)])
    m.lathe(elbow,arm,folds+[(.50,.085),(.70,.09)],HIDE,40,.94)

    m.joint=1
    # A doubled leather loop runs through the palm. Turn a tucked end back
    # toward the rider's cuff, with a stitched lip and two small keepers.
    m.lathe(center,axis,[(-.075,.013),(-.051,.016),(.053,.016),(.07,.013),(.076,.003)],HIDE,24)
    for j in range(9):
        m.lathe(center+(.0125*j-.05)*axis,axis,[(-.004,.015),(-.002,.0165),(.004,.016)],HIDE,18)
    for y in (-.060,.056):
        m.lathe(center+y*axis,axis,[(-.006,.016),(-.004,.018),(.004,.018),(.006,.016)],BRASS,24)
    t=np.linspace(0,1,34)[:,None]
    end=center-.069*axis
    tail=end+np.sin(t*np.pi)*(-.078*UP+.027*side*X)+t*(wrist-end-.032*Z-.035*UP)
    strap(m,tail,.033,.012,X,HIDE)
    for edge in (-1,1):
        strap(m,tail+edge*.011*X,.0013,.013,X,BRASS)
    m.lathe(end,axis,[(-.008,.015),(-.002,.017),(.007,.016)],IRON,22)
    m.lathe(np.zeros(3),axis,[(-.014,.014),(-.008,.019),(.006,.018),(.012,.004)],HIDE,20)
    gauntlet(m,center,axis,wrist,side<0)
    mesh_file(folder/f'rider_{key}.smesh',data(m))
    inputs=np.tile(np.eye(4,dtype='<f4')[:3],(17,2,1,1))
    pose=finger_rig.animate(m,inputs,'Pull','rider_'+key).astype('<f4')
    assert len(pose)==17 and np.isfinite(pose).all()
    (folder/f'rider_{key}.sanim').write_bytes(b'SANM'+struct.pack('<III16sIIf',pose.shape[1],1,17,b'Pull',0,16,1.)+pose.tobytes())
