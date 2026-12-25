"""Close-rank infantry fittings. Metres, +Y up, +Z forward, original 17 joints.

Only fitted equipment goes here. Keep the original gambeson and surcoat for
the insignia, faction colours and cloth deformation. Every article uses the
same scanned leather and hammered metal atlas as the player's weapons.
"""
import numpy as np
from math import sin, cos, pi, tau

if __package__:
    from .close_weapons import Weapon, unit, data, HIDE, IRON, BRASS, WOOD, BLADE
else:
    from close_weapons import Weapon, unit, data, HIDE, IRON, BRASS, WOOD, BLADE

X,Y,Z = np.eye(3)

# Sample only the blue-grey steel flats of the weapon atlas. Crossing the
# full blade texture would paint its central gold inlay onto every rivet.
STEEL = (.553,.089,.588,.497)
FORGED = (.771,.691,.987,.946)
POLISHED = (.516,.049,.535,.847)
BUFF = (.804,.018,.945,.288)


def rivet(mesh, p, n, r=.004, tile=BRASS):
    axis = unit(n)
    u = unit(np.cross(axis, np.eye(3)[np.argmin(abs(axis))]))
    v = np.cross(axis,u)
    th = np.linspace(0,tau,7)[:,None]
    d = u*np.sin(th)+v*np.cos(th)
    mesh.panel([p+r*(d-.15*axis), p+r*(.82*d+.42*axis), p+r*(.07*d+.65*axis)],axis,tile)


def strip(mesh, points, width, normal, tile, depth=.0025):
    """Chamfered strip on a changing surface. Width is measured across the tape."""
    p = np.asarray(points)
    n = np.broadcast_to(normal,p.shape)
    d = unit(np.cross(np.gradient(p,axis=0),n))
    w = np.broadcast_to(width,(len(p),))[:,None]*.5
    section = [(-.83,-1),(-1,0),(-.80,1),(.80,1),(1,0),(.83,-1),(-.83,-1)]
    for (a,b),(c,e) in zip(section,section[1:]):
        verts = np.stack([p+w*x*d+depth*y*n for x,y in ((a,b),(c,e))],1)
        uv = np.stack(np.meshgrid([.5+.46*a,.5+.46*c],np.linspace(.01,.99,len(p))),-1)
        mesh.panel(verts,(n*(b+e)+d*(a+c))[:,None],tile,uv)


def rosette(m,p,n,up,r,lobes,trim):
    """Pressed leaves on a dished washer with a peened central pin."""
    u=unit(up-n*(up@n))
    v=np.cross(n,u)
    a=np.linspace(0,tau,4*lobes+1)[:,None]
    radial=np.cos(a)*u+np.sin(a)*v
    m.lathe(p,n,[(-.39*r,.84*r),(.04*r,r),(.12*r,.95*r),
                 (.12*r,.86*r),(.06*r,.8*r),(.06*r,.08*r)],IRON,2*lobes)
    lobe=.64+.21*np.cos(lobes*a)
    def row(t,d):
        return p+r*(t*radial+d*n)
    m.panel([row(lobe,.04),row(lobe*.89,.13),row(.38,.115+.15*lobe),
             row(.21,.15)],n+radial*.25,trim)
    rivet(m,p+.16*r*n,n,r*.25,STEEL)


def fittings(w,kind,variant):
    """Different armouries issue a mix of patched and well-kept suits."""
    role = ('swordsman','spearman','archer').index(kind)
    pick = (variant+role+int(w))%3
    shell = (FORGED,IRON,IRON)[pick]
    binding = (STEEL,BUFF,BRASS if w else STEEL)[pick]
    if not w and kind=='swordsman' and pick==1:
        binding=BRASS
    return shell,binding


def helm(m, w, k, variant):
    # Cross-sections run from brow to crown. The crown of a sallet or
    # bascinet moves towards the nape. The raised sides of the kettle
    # brim clear the ear lames, which are fastened inside the turned edge.
    m.joint=4
    selection = {
        ('swordsman',True): ('bascinet','sallet','kettle'),
        ('spearman',True): ('kettle','spangen','bascinet'),
        ('archer',True): ('cap','sallet','kettle'),
        ('swordsman',False): ('kettle','bascinet','sallet'),
        ('spearman',False): ('sallet','kettle','spangen'),
        ('archer',False): ('spangen','kettle','cap'),
    }
    style=selection[k,w][variant]
    # Height, sweep, upper bowl profile, channels, depth and nape lames.
    cap,crest,radii,count,depth,rows={
        'bascinet':(1.893,-.043,(.102,.089,.058,.025,.012),8,.0045,3),
        'sallet':  (1.833,-.024,(.105,.096,.081,.057,.024),4,.0025,2),
        'spangen': (1.870,-.006,(.099,.080,.049,.022,.012),6,.002,1),
        'cap':     (1.817,-.010,(.102,.095,.079,.053,.022),8,.001,0),
        'kettle':  (1.822,-.008,(.103,.094,.076,.048,.018),12,.0026,1)
    }[style]
    arch=k=='archer'
    if arch:
        rows=min(rows,1)
    cap+=.009*int(w)-.004*variant
    if style=='cap':
        cap=1.819 if w else 1.816
    shell,trim=fittings(w,k,variant)
    pins=BRASS if w and variant!=1 else POLISHED if variant==0 else IRON
    if style=='cap':
        shell=BUFF
    if style=='spangen' and w:
        trim=BRASS
    a=np.linspace(0,tau,49)[:,None]
    normal=X*np.sin(a)+Z*np.cos(a)
    phase=1.73*variant+.73*int(w)+.57*int(arch)
    # Local impact dimples and a nick on the outside lip. Use circular
    # differences to give both ends of the UV seam the same displacement.
    dent=.001*np.sin(7*a+phase)+.00063*np.cos(a*11+.4*phase)
    dent-=.0048*np.exp(-92*(1-np.cos(a-1.3-phase)))
    nick=.0028*np.exp(-142*(1-np.cos(a-2.4+phase)))
    wave=-.008*np.sin(a)**2+.003*np.cos(a)
    def ring(y,r,offset=0,fall=1):
        return (np.sin(a)*X+np.cos(a)*1.14*Z)*(r+dent*min(1,r/.06)) + (y+fall*wave)*Y + offset*Z
    sections=[(1.702,.101,0),(1.723,.105,0),(1.747,radii[0],-.002),
              (1.747+(cap-1.747)*.39,radii[1],.32*crest),
              (1.747+(cap-1.747)*.69,radii[2],.65*crest),
              (cap-.011,radii[3],.89*crest),(cap-.002,radii[4],crest),(cap,.0007,crest)]
    dome=np.stack([ring(y,r,z,min(1,r/.080)) for y,r,z in sections])
    flute=.5-.5*np.cos(a*count)
    fade=np.array([0,0,.52,1,.80,.37,0,0])[:,None,None]
    dome-=fade*depth*flute*normal
    # Place the UV seam behind the wearer and rotate the marks between
    # helmets. A nearly vertical grain follows the fall of the crown.
    order=(np.arange(49)+24)%48
    u=(.04+.03*variant)+np.linspace(0,.86,49)
    uv=np.stack(np.meshgrid(u,[.01,.12,.27,.49,.71,.85,.94,.99]),-1)
    m.panel(dome[:,order],normal[order]+Y*.5,shell,uv)
    ribs={'bascinet':[0,24],'sallet':[],'spangen':range(0,48,8),
          'cap':[0,12,24,36],'kettle':[]}[style]
    for i in ribs:
        ns=np.tile(normal[i],(len(sections)-1,1))
        ns[2:]+=np.linspace(.1,2,len(ns)-2)[:,None]*Y
        ns=unit(ns)
        strip(m,dome[:-1,i]+ns*.001,[.018,.017,.015,.014,.011,.008,.006],
              ns,IRON if style=='cap' else trim)
        for j in (2,4):
            rivet(m,dome[j,i]+ns[j]*.003,ns[j],.0028,pins)
    if style in ('spangen','bascinet'):
        m.lathe(Y*cap+Z*crest,Y,[(-.009,.022),(.001,.016),(.007,.01),(.011,.0008)],trim,16)
    else:
        # A low flattened seam cap replaces a spike on workman's helmets.
        m.lathe(Y*cap+Z*crest,Y,[(-.005,.019),(.0005,.014),(.002,.0008)],shell,16)
    if style=='sallet':
        # Hammered central comb tapers away into the brow and neck guard.
        path=np.vstack((dome[1:7,0],dome[7,0],dome[6:0:-1,24]))
        ns=unit(np.cross(np.gradient(path,axis=0),X)*-1)
        height=np.array([0,.003,.007,.012,.015,.016,.016,.016,.014,.012,.008,.004,0])[:,None]
        # Concave shoulders of the fold frame the raised spine.
        base=path-.002*ns
        m.panel([base-X*.012,path+height*ns*.38-X*.006,
                 path+height*ns+.001*ns,path+height*ns*.38+X*.006,base+X*.012],ns,shell)
    # Lining, turned brow band and individual peened pins.
    m.panel([ring(1.713,.091),ring(1.699,.093),ring(1.699,.103)],-normal-Y,HIDE)
    m.panel([ring(1.699,.103),ring(1.702,.107),ring(1.721,.107),ring(1.727,.103)],normal,
            HIDE if style in ('cap','spangen') else shell)
    for h in ((1.702,1.722) if style in ('bascinet','spangen') else (1.702,)):
        m.panel([ring(h-.0025,.106),ring(h,.109),ring(h+.0025,.106)],normal,trim)
    for j in range(0,48,4 if w else 6):
        rivet(m,ring(1.712,.107)[j],normal[j],.0041,pins)
    # The turned edge rests against a quilted liner. Above the eyes
    # the seam dips only a few millimetres, clearing the eyelids.
    edge=ring(1.699,.099)
    bulge=.003+.002*np.cos(22*a+phase)
    m.panel([edge-.007*normal+.005*Y,edge-.008*normal-.005*Y,
             edge+bulge*normal-.007*Y,edge+.004*normal+.001*Y],
            normal-.8*Y,BUFF)
    # The kettle hat and leather cap have no cheek plates. Give the
    # lighter helmets a separate leather fastening tab over each temple.
    for s in (-1,1):
        j=8 if s==1 else 40
        p=ring(1.713,.108)[j]
        u=unit(normal[j])
        across=np.cross(u,Y)
        if style in ('cap','kettle','sallet'):
            strap=np.array([p+.010*Y,p-.006*Y,p-.024*Y-.003*u,
                            p-.039*Y-.006*u,p-.045*Y-.014*u])
            strip(m,strap,[.019,.022,.018,.018,.013],u,HIDE,.002)
            rivet(m,strap[1]+u*.002,u,.0037,pins)
            m.lathe(strap[3],across,[(-.014,.003),(.014,.003)],trim,7)
        elif style in ('spangen','bascinet'):
            # Raised hinge beneath the fluted skull. Steel over leather.
            m.lathe(p,u,[(-.006,.014),(.002,.014),(.005,.011),(.005,.006)],
                    IRON,12)
            rivet(m,p+.005*u,u,.007,pins)
    if style=='kettle':
        radius=(.151 if arch else .172 if k=='spearman' else .157)-.008*int(w)
        tilt=.005*np.cos(a*3+phase)+.005*np.cos(a)+.008*np.sin(a)**2-nick
        def brim(r,h):
            return ring(h,r)+Y*tilt*((r-.101)/(radius-.101))
        m.panel([brim(.102,1.735),brim(.114,1.727),brim(radius-.01,1.708),brim(radius,1.704)],Y,shell)
        m.panel([brim(.101,1.723),brim(.114,1.721),brim(radius,1.699)],-Y,IRON)
        m.panel([brim(radius-.004,1.698),brim(radius+.002,1.698),brim(radius+.004,1.703),
                 brim(radius,1.706),brim(radius-.005,1.705)],normal,trim)
    # A sallet's tail flares over the neck. Articulated lames wrap the
    # skull on other styles, leaving the temples and jaw free to move.
    for j in range(rows):
        angle=(1.02 if style=='bascinet' else 1.26)+.12*j
        b=np.linspace(angle,tau-angle,33)[:,None]
        direction=np.sin(b)*X+1.14*np.cos(b)*Z
        tail=np.maximum(-np.cos(b),0)**2 if style=='sallet' else 0
        def skirt(t,r):
            return (direction*(.102+.006*j+r)+(1.707-.024*j-t-.014*np.cos(b)**2)*Y
                    -tail*(j*.025+t*.92)*Z)
        m.panel([skirt(0,-.003),skirt(.011,.003),skirt(.031,.009),skirt(.034,.007),
                 skirt(.034,.002)],direction,shell)
        m.panel([skirt(.028,.008),skirt(.030,.010),skirt(.032,.008)],direction,
                trim if j==rows-1 else IRON)
        for idx in (1,8,16,24,31):
            rivet(m,skirt(.015,.004)[idx],unit(direction[idx]),.0038,pins)
        if j==0 and style=='bascinet':
            for idx in (4,28):
                rosette(m,skirt(.014,.005)[idx],unit(direction[idx]+.31*Y),Y,
                        .013,6 if w else 5,trim)
    for side in (-1,1):
        # Stitched cheek pieces under the chinstrap. Leave the forward
        # jaw open so the mouth and separate beard chains remain free.
        q=np.linspace(-.56,.61,15)[:,None]
        pad=side*X*np.cos(q)+Z*np.sin(q)
        def cheek(t,r):
            dr=.0022*np.cos(q*19+phase)*np.sin(t*pi)
            low=1.583+.040*q*q+.009*q-.009*int(style=='bascinet')
            return pad*(.102-.021*t+r+dr)+Y*(1.701+(low-1.701)*t)
        m.panel([cheek(0,-.005),cheek(.20,0),cheek(.57,.0015),
                 cheek(.94,0),cheek(1,-.003),cheek(.98,-.010)],pad,BUFF)
        m.panel([cheek(.89,.0008),cheek(.94,.002),cheek(.98,0)],pad,
                HIDE if style!='bascinet' else IRON)
        path=np.array([[.094,1.698,.053],[.089,1.661,.047],[.085,1.622,.039],
                       [.078,1.589,.034],[.055,1.566,.029],[.008,1.553,.019]])*[side,1,1]
        ns=unit(np.array([[side,-d,.18] for d in (0,.12,.3,.55,1.1,5.0)]))
        strip(m,path,.015,ns,HIDE)
        for idx in (1,3):
            rivet(m,path[idx]+ns[idx]*.002,ns[idx],.0036,pins)
        if side==1:
            # Oval keeper and the steel tongue against the leather tab.
            loop=path[2]+.003*ns[2]
            u=unit(np.cross(ns[2],Y))
            d=np.cross(u,ns[2])
            for s in (-1,1):
                m.lathe(loop+.009*u*s,d,[(-.011,.0018),(.011,.0018)],trim,6)
                m.lathe(loop+.010*d*s,u,[(-.009,.0018),(.009,.0018)],trim,6)
            m.lathe(loop+.002*ns[2],d,[(-.011,.0014),(.005,.0014)],pins,6)
    if style=='spangen' and not arch:
        path=np.array([[0,1.726,.123],[0,1.701,.126],[0,1.689,.131],[0,1.654,.136],[0,1.642,.136]])
        strip(m,path,[.016,.027,.013,.013,.016],Z,IRON,.003)
        rivet(m,path[1]+.003*Z,Z,.0038,pins)


def collar(m,w,kind,variant):
    arch=kind=="archer"
    m.joint=2
    a=np.linspace(0,tau,41)[:,None]
    ca,sa=np.cos(a),np.sin(a)
    n=X*sa+Z*ca
    # Two overlapping neck plates with a dipped throat, rear lip and
    # a separate leather lining. The lower skirt arches over both shoulders.
    def loop(y,rx,rz,dip=0):
        return X*sa*rx+Z*(ca*rz-.004)+Y*(y-dip*abs(ca)**1.6)
    shell,trim=fittings(w,kind,variant)
    lining=BUFF if arch else shell
    if (variant==2 and not w) or (kind=='spearman' and w and variant==1):
        lining=BUFF
    # Raised padded stand collar. Keep it on the neck, with a weighted
    # overlap into the gorget as the chin follows a turning head.
    start=len(m.vertices)
    rib=.0018*np.cos(17*a+.82*variant)
    m.panel([loop(1.582,.058,.059,.024),loop(1.584,.069,.070,.021),
             loop(1.578,.074,.076,.022)+rib*n,
             loop(1.561,.083,.083,.013)+rib*n,loop(1.548,.081,.080,.008)],n+.6*Y,BUFF)
    m.panel([loop(1.580,.072,.075,.021),loop(1.581,.075,.078,.021),
             loop(1.577,.076,.079,.021)],n+.35*Y,HIDE)
    for panel in m.vertices[start:]:
        share=np.clip((panel[:,1]-1.548)/.048,0,.82)
        panel[:,9]=3
        panel[:,13]=share
        panel[:,12]=1-share
    m.panel([loop(1.533,.055,.056),loop(1.554,.067,.067),loop(1.549,.078,.078),
             loop(1.496,.11,.11)],n+Y,HIDE)
    m.panel([loop(1.555,.078,.079),loop(1.55,.089,.089),loop(1.524,.115,.12),
             loop(1.515,.11,.115)],n+Y,lining)
    m.panel([loop(1.553,.078,.078),loop(1.554,.085,.085),loop(1.55,.089,.089)],n+Y,trim)
    r=.147 if w else .165
    m.panel([loop(1.536,.107,.114),loop(1.520,.14,r-.024,.008),
             loop(1.504,.181,r,.027),loop(1.499,.200,r+.004,.070),
             loop(1.488,.189,r-.004,.067)],n+Y,lining)
    m.panel([loop(1.5,.198,r+.004,.064),loop(1.499,.201,r+.006,.069),
             loop(1.498,.200,r+.004,.072)],n+Y,trim)
    # A shallow double roll separates the upper lame from the chest plate.
    m.panel([loop(1.529,.113,.115),loop(1.526,.121,.124),
             loop(1.524,.121,.124),loop(1.521,.117,.120)],n+.5*Y,
            BUFF if arch else POLISHED)
    if variant==1:
        m.panel([loop(1.535,.11,.117),loop(1.531,.137,r-.014,.008),
                 loop(1.513,.169,r-.002,.021),loop(1.509,.165,r-.008,.021)],n+Y,shell)
        m.panel([loop(1.518,.165,r-.003,.021),loop(1.514,.171,r,.021),
                 loop(1.512,.169,r-.003,.021)],n+Y,trim)
    # Reinforced breast section. Rolled rim, raised medial ridge and a
    # shallow crease above the lower lip give the gorget real thickness.
    if not arch:
        p=np.linspace(-.97,.97,33)[:,None]
        radial=np.sin(p)*X+np.cos(p)*Z
        def plate(t,h):
            depth=.008*np.exp(-18*np.abs(p))*(1-t*.54)
            recess=.0014*np.cos(p*16+variant)*t
            y=1.519-(.119-.044*p*p+.010*(variant==0))*t
            rz=(r+.004)-.033*(1-t)**3
            rx=.134+.062*np.sin(t*1.87)
            return (np.sin(p)*X*rx+Z*(np.cos(p)*rz-.004)+Y*(y-.007*np.cos(p))+
                    radial*(h+depth+recess))
        m.panel([plate(0,-.009),plate(.15,.003),plate(.48,.007),
                 plate(.78,.009),plate(.89,.009),plate(.92,.006),
                 plate(.97,.010),plate(1,.007),plate(.99,-.009)],radial+.20*Y,lining)
        m.panel([plate(.951,.009),plate(.978,.011),plate(.993,.009)],radial,
                POLISHED if variant else trim)
        for j in (3,8,24,29):
            rivet(m,plate(.82,.009)[j],radial[j],.0045,STEEL if variant else BRASS)
        # Wrapped closures could be opened to fit the gorget.
        for j in (4,28):
            path=np.array([plate(t,h)[j] for t,h in
                           ((.23,.005),(.39,.007),(.58,.010),(.71,.010))])
            strip(m,path,[.013,.018,.018,.012],radial[j],HIDE,.002)
            rivet(m,path[0]+.002*radial[j],radial[j],.0036,trim)
            rivet(m,path[-1]+.002*radial[j],radial[j],.0036,trim)
    for j in range(0,40,4 if w else 5):
        rivet(m,loop(1.502,.194,r+.004,.05)[j],unit(n[j]+Y),.005,IRON if variant else BRASS)
    if variant==2:
        return
    # Pin and raised separating ring of a cloak brooch.
    q=loop(1.502,.194,r+.004,.05)[4]
    normal=unit(n[4]+Y)
    m.lathe(q,normal,[(-.007,.019),(.001,.022),(.006,.021),(.007,.018),(.005,.016)],trim,20)
    m.lathe(q,normal,[(.005,.017),(.009,.011),(.01,.001)],IRON,16)
    rivet(m,q+.010*normal,normal,.0055)

def links(m,centers,tangents,ups,radius,tile):
    """Riveted rings of six flat facets, two triangles deep, so that a whole curtain stays affordable."""
    a=np.linspace(0,tau,7)[:,None]
    for i,(c,tangent,up) in enumerate(zip(centers,tangents,ups)):
        radial=np.sin(a)*tangent+np.cos(a)*up
        out=np.cross(tangent,up)
        out=out if out@(c-np.array([0,c[1],0]))>0 else -out
        m.panel([c+radius*1.13*radial-.0008*out,c+radius*radial+.0009*out,c+radius*.80*radial-.0008*out],
                out,tile(i))


def lining(m,rows,normal):
    """The dark padded cloth behind mail: gaps between rings show it, never the skin or the sky."""
    m.panel(rows,normal,HIDE)


def mail(m,w):
    """Three rows of alternate tilted riveted links below the throat plate."""
    m.joint=2
    def hang(t,j,inside=0.):
        front=np.maximum(np.cos(t),0.)**2
        return ((.195-inside)*np.sin(t)[:,None]*X
                +(1.492-.0092*j-.069*abs(np.cos(t))**1.6-.036*front)[:,None]*Y
                +(((.148 if w else .166)-.002*j+.001*front-inside)*np.cos(t)-.004)[:,None]*Z)
    for j in range(3):
        t=(np.arange(88)+.5*(j%2))*tau/88
        normal=np.sin(t)[:,None]*X+np.cos(t)[:,None]*Z
        sideways=np.cos(t)[:,None]*X-np.sin(t)[:,None]*Z
        tangent=.94*sideways+(.342 if j%2 else -.342)*normal
        links(m,hang(t,j),tangent,np.broadcast_to(Y,tangent.shape),.0078,
              lambda i: IRON if (i%5 or not w) else STEEL)


def straps(m,w,kind,variant):
    # Attach the load-bearing straps to the same interpolated spine/chest
    # frames as the tunic. A small bow in the straps seats them on the cloth.
    arch=kind=='archer'
    for face in (-1,1):
        if face>0 and not arch:
            continue
        for s in ([1] if arch else [-1,1]):
            m.joint=2
            top=.158 if not w else .143
            z=.14 if not w else .13
            p=np.array([[.13,1.466,top-.016],[.114,1.415,top-.010],[.082,1.368,z],
                        [.055,1.33,z+.006],[.02,1.285,z+.003],[-.031,1.221,z-.002],
                        [-.087,1.148,z-.013],[-.131,1.078,z-.037],[-.159,1.043,z-.053]])
            p[:,0]*=s
            p[:,2]*=face
            n=unit(face*Z+p[:,0,None]*X*4.5)
            # The levy's mail shirt sits proud of the quilted jacket.
            if not w and kind=='swordsman':
                p+=n*np.array([.0,.002,.009,.010,.009,.009,.007,.004,0])[:,None]
            p+=n*(.009 if s==1 else .003)
            start=len(m.vertices)
            strip(m,p,.045 if arch else .032,n,HIDE,.0036)
            for j in (2,5,6,7):
                rivet(m,p[j]+n[j]*.003,n[j],.0034)
            # Flat bronze clasp and a leather keeper over the return.
            j=3 if s==1 else 5
            d=unit(p[j+1]-p[j-1])
            u=unit(np.cross(d,n[j]))
            base=p[j]+.005*n[j]
            size=.024 if arch else .018
            for sign in (-1,1):
                m.lathe(base+sign*size*u,d,[(-.023,.003),(.023,.003)],BRASS,6)
                m.lathe(base+sign*.021*d,u,[(-size,.003),(size,.003)],BRASS,6)
            m.lathe(base-.045*d,u,[(-size,.006),(size,.006)],HIDE,8)
            for v in m.vertices[start:]:
                y=v[:,1]
                v[:,8:11]=[2,1,0]
                v[:,12]=np.clip((y-1.11)/.18,0,1)
                v[:,14]=np.clip((1.12-y)/.12,0,1)
                v[:,13]=1.-v[:,12]-v[:,14]
    tassets(m,w,kind)


def tassets(m,w,kind):
    arch=kind=='archer'
    # Three lames suspended from either hip with a broad gap over the
    # surcoat. The rear scabbard loops pass beneath the left hand plate.
    for side in (-1,1):
        m.joint=8 if side>0 else 14
        a=np.linspace(.40,1.36,13)[:,None]
        n=side*X*np.sin(a)+Z*np.cos(a)
        for j in range(2 if arch else 3):
            y=1.028-j*.045
            def panel(t,offset):
                r=(.191 if w else .210)+.008*j+offset
                return Y*(y-t+.019*np.cos(a*3.1))+n*(r*X+Y+(r-.033)*Z)
            m.panel([panel(0,-.005),panel(.009,.004),panel(.050,.011),panel(.062,.016),
                     panel(.065,.012),panel(.066,-.007)],n,HIDE if arch else IRON)
            m.panel([panel(.058,.014),panel(.061,.017),panel(.064,.015)],n,BRASS if w else STEEL)
            for i in (2,10):
                rivet(m,panel(.02,.007)[i],n[i],.004)
        if kind=='swordsman':
            m.joint+=1
            knee=np.array([.115*side,.52,.031])
            q=np.linspace(-1.78,1.78,17)[:,None]
            n=X*np.sin(q)+Z*np.cos(q)
            def cup(h,r):
                return knee+h*Y+r*n
            m.panel([cup(.072,.038),cup(.051,.068),cup(.022,.079),cup(0,.084),
                     cup(-.031,.074),cup(-.059,.063),cup(-.069,.039)],n,IRON)
            for h in (-.041,.041):
                m.panel([cup(h-.006,.069),cup(h,.076),cup(h+.006,.068)],n,BRASS)
            for i in (2,14):
                rivet(m,cup(0,.084)[i],n[i],.006)

def shoulder(m,side,w,kind,variant,light=False):
    # A light one is a cap and a single lame, with the sleeve bare below it.
    sign=np.array([side,1,1])
    arm=5 if side>0 else 11
    m.joint=arm
    sh=np.array([.195,1.445,-.005])*sign
    el=np.array([.359293,1.218433,-.02])*sign
    axis=unit(el-sh)
    outward=unit(np.cross(Z,axis))*side
    a=np.linspace(-2,2,20)[:,None]
    n=outward*np.cos(a)+Z*np.sin(a)
    heavy=kind!='archer'
    shell,trim=fittings(w,kind,variant)
    # Some archers and levies wear a cuir-bouilli spaulder. A swordsman
    # with fewer lames on his weapon side can lift that arm more easily.
    leather=not heavy or (variant==2 and not w)
    ornate=heavy and w and variant==0
    skin=BUFF if leather else shell
    pins=BRASS if ornate else POLISHED if variant==0 else IRON
    size=(1.09 if ornate else 1.04 if heavy else .92)-(.05 if light and heavy else 0)
    if kind=='swordsman' and side==1:
        size+=.045
    def cup(t,r):
        return sh+t*axis+n*r*size
    dome=[(-.097,.002),(-.094,.036),(-.074,.071),(-.047,.095),
          (-.008,.111),(.036,.111),(.043,.104)]
    angles=np.linspace(-2,2,39)[:,None]
    rays=outward*np.cos(angles)+Z*np.sin(angles)
    # A restrained fan of pressed flutes on the higher-quality plate.
    # Leather has shallow stitched channels. Leave plain iron unfluted.
    pleat=(.0043 if ornate else .0016 if leather else .00065)*(1-np.cos(angles*(8+variant)))
    # Soften one side of the shoulder where an impact raised a small dent.
    pleat+=.005*np.exp(-78*(angles-side*(.51+variant*.24))**2)
    dome_rows=[sh+t*axis+rays*size*(r-depth*pleat)
               for (t,r),depth in zip(dome,(0,.28,.78,1,.68,.1,0))]
    m.panel(dome_rows,rays-axis*.6,skin)
    # Folded lip above the sliding plates. The undercut stays dark
    # when the attacker raises an arm into direct sunlight.
    m.panel([cup(.025,.110),cup(.031,.115),cup(.037,.115),
             cup(.042,.113),cup(.043,.101)],n+.2*axis,BUFF if leather else skin)
    m.panel([cup(.033,.115),cup(.037,.116),cup(.039,.114)],n,
            HIDE if leather else POLISHED)
    if ornate and side==1:
        rosette(m,sh-.012*axis+.110*size*outward,unit(outward-.20*axis),
                -axis,.029,8,BRASS)
    elif leather or variant==1:
        # An iron reinforcement crosses the outside of the leather cap.
        # Place each end on the actual curved surface to seat both nails.
        for i in ((13,25) if leather else (19,)):
            path=np.array(dome_rows)[1:-1,i]
            normal=unit(rays[i]-np.array([2.3,1.4,.61,.19,0])[:,None]*axis)
            strip(m,path+.0007*normal,[.010,.016,.018,.016,.011],normal,
                  IRON if leather else STEEL,.0022)
            for j in (1,4):
                rivet(m,path[j]+.003*normal[j],normal[j],.0042,pins)
    else:
        for i in (8,19,30):
            rivet(m,dome_rows[4][i],rays[i],.005,pins)
    # A narrow rolled lip frames the lower edge of each successive plate.
    # The interior opening rises towards the armpit for easier reach.
    rows=1 if light else 2 if leather or (side<0 and kind=='swordsman') else 3
    for j in range(rows):
        t=.027+j*.041
        r=.111-j*.005
        curve=(.008 if variant==1 else .004)*np.cos(a*2.7)
        # Stagger a battered edge on the sword arm. The same deformation
        # drives the hem and its rivets so there is no floating trim.
        if side<0:
            curve-=.0037*np.exp(-58*(a+.73-.63*j-.24*variant)**2)
        def lame(dt,dr):
            return cup(t+dt+curve*(dt/.052),r+dr)
        m.panel([lame(0,-.009),lame(.017,-.003),lame(.029,-.001),
                 lame(.038,.0005),lame(.040,-.0015),lame(.043,.0003),
                 lame(.049,.003),lame(.053,.001),lame(.053,-.006),
                 lame(.049,-.012)],n,skin)
        binding=trim if j==rows-1 or ornate else IRON
        m.panel([lame(.044,0),lame(.048,.0037),lame(.051,.003)],n,
                POLISHED if binding==IRON and not leather else binding)
        # Leather hinge and slotted iron keeper at the suspension point.
        i=15 if side<0 else 4
        tab=np.array([lame(dt,dr)[i] for dt,dr in
                      ((.012,-.002),(.021,.001),(.035,.003),(.039,.002))])
        strip(m,tab,[.016,.018,.018,.014],n[i],HIDE,.0021)
        rivet(m,tab[2]+.002*n[i],n[i],.0038,trim)
        for i in ((2,5,14,17) if variant==0 else (3,16)):
            rivet(m,lame(.028,-.001)[i],n[i],.0042,pins)
    for i in (2,5,8,11,14,17):
        rivet(m,cup(.015,.112)[i],n[i],.0045,pins)
    if light:
        return
    # Rerebrace under the pauldrons. Fit around the levy's thicker mail
    # sleeve, with a scalloped elbow opening to let the arm flex.
    mail_sleeve=not w and kind=='swordsman'
    radius=.107 if mail_sleeve else .082
    def shell(t,r):
        travel=np.clip((t-.12)/.12,0,1)
        return sh+(t-.023*np.sin(a)**2*travel)*axis+n*(radius+r)
    m.panel([shell(.112,-.012),shell(.127,.007),shell(.173,.003),
             shell(.232,0),shell(.238,-.004),shell(.238,-.014)],n,
            skin)
    m.panel([shell(.222,0),shell(.226,.003),shell(.231,0)],n,trim)
    for t,r in ((.163,radius+.01),(.202,radius+.007)):
        m.lathe(sh+t*axis,axis,[(-.011,r-.011),(-.009,r),(.009,r),(.011,r-.011)],HIDE,24)
        for j in (3,9,16):
            rivet(m,sh+t*axis+n[j]*r,n[j],.0042)
    m.joint=arm+1
    fore=unit(np.array([.13154,-.2053,.035])*sign)
    m.lathe(el,fore,[(-.045,.045),(-.026,.066),(.005,.073),(.026,.07),
                     (.046,.059),(.054,.056)],skin,18)
    m.lathe(el,fore,[(.023,.071),(.026,.073),(.03,.069)],trim,18)
    m.lathe(el,fore,[(.045,.057),(.048,.066),(.069,.065),(.078,.058)],HIDE,18)


def boots(m,side,w,kind,variant):
    """Last, welt and folded uppers in the original leg and foot frames."""
    shin=9 if side>0 else 15
    foot=shin+1
    origin=.120*side
    shell,trim=fittings(w,kind,variant)
    metal=kind=='swordsman' or (kind=='spearman' and variant!=2)
    a=np.linspace(0,tau,21)[:,None]
    sa,ca=np.sin(a),np.cos(a)
    n=X*sa+Z*ca
    m.joint=foot

    # The same foot bone drives the sole and welt. Give the ball room
    # for toes but pull the instep inward beneath the arch of the foot.
    def last(y,width,length,offset):
        toe=np.maximum(0,ca)
        r=width*(1+.12*ca-.15*np.exp(-((ca+.22)/.32)**2))
        z=offset+length*ca
        return (X*(origin+r*sa+side*.006*toe)+Z*z+
                Y*(y+.014*toe**5+.005*np.exp(-((ca+.2)/.25)**2)))
    sole=last(.004,.060,.155,.061)
    center=np.array([origin,.004,.061])
    m.panel([sole,center+.014*(sole-center)],-Y,BUFF)
    m.panel([sole,last(.009,.062,.156,.061),last(.018,.062,.156,.061),
             last(.021,.058,.152,.061)],n,HIDE)
    m.panel([last(.019,.061,.155,.061),last(.024,.063,.156,.061),
             last(.028,.060,.153,.061)],n,BUFF)

    begin=len(m.vertices)
    # Pleated leather vamp. The upper ankle blends with the shin so the
    # heel and calf remain connected when the foot rolls off the ground.
    def shaft(y,r,depth,back,crease=0):
        return X*(origin+r*sa)+Y*(y+crease*np.cos(3*a+variant))+Z*(depth*ca+back)
    m.panel([last(.021,.059,.153,.061),last(.046,.060,.149,.061),
             last(.065,.056,.139,.053),last(.076,.054,.109,.024),
             last(.099,.054,.081,.004),shaft(.115,.054,.069,-.012),
             shaft(.125,.059,.069,-.014,.006),shaft(.137,.055,.065,-.014,.005),
             shaft(.150,.060,.065,-.014,.008),shaft(.166,.053,.060,-.015,.004),
             shaft(.184,.055,.061,-.015,.003),shaft(.228,.057,.064,-.014),
             shaft(.285,.064,.072,-.013),shaft(.348,.072,.083,-.012),
             shaft(.399,.082,.089,-.009),shaft(.452,.080,.086,-.004),
             shaft(.462,.069,.077,-.001)],n+Y*.22,BUFF)
    for v in m.vertices[begin:]:
        amount=np.clip((v[:,1]-.079)/.082,0.,1.)
        v[:,9]=shin
        v[:,12]=1-amount
        v[:,13]=amount

    m.joint=shin
    # Folded cuff around the opening, plus a stitched rear seam.
    height=.445 if metal else .418 if variant==1 else .436
    m.panel([shaft(height-.034,.082,.089,-.009,.005),
             shaft(height-.030,.089,.097,-.009,.005),
             shaft(height+.011,.086,.094,-.005,.006),
             shaft(height+.017,.077,.085,-.005,.006),
             shaft(height+.014,.062,.067,-.005,.006)],n+Y*.22,HIDE)
    seam=np.array([shaft(y,r,d,z)[10] for y,r,d,z in (
        (.180,.054,.061,-.015),(.227,.057,.064,-.014),(.285,.064,.072,-.013),
        (.348,.072,.083,-.012),(.399,.082,.089,-.009),(.443,.080,.086,-.005))])
    strip(m,seam,.013,-Z,HIDE,.002)
    if metal:
        # Flared greave with a shallow shin ridge and rolled top edge.
        b=np.linspace(-1.38,1.38,13)[:,None]
        normal=X*np.sin(b)+Z*np.cos(b)
        def plate(y,r,z,lip=0):
            return (X*(origin+r*np.sin(b))+Y*(y+lip*np.cos(b))+
                    Z*(z+r*1.11*np.cos(b)+.007*np.exp(-(b/.29)**2)))
        m.panel([plate(.164,.056,-.012,.008),plate(.174,.061,-.012,.008),
                 plate(.223,.062,-.012),plate(.321,.075,-.011),
                 plate(.390,.085,-.009),plate(.430,.089,-.006,.017),
                 plate(.439,.092,-.005,.017),plate(.441,.082,-.005,.017)],normal,shell)
        m.panel([plate(.426,.089,-.006,.017),plate(.433,.093,-.006,.017),
                 plate(.438,.091,-.006,.017)],normal,trim)
        for i in (1,11):
            rivet(m,plate(.386,.085,-.009)[i],normal[i],.0036,IRON)
    # Canted straps and squared keepers sit on the outside of each calf.
    for y,r,d,z in ((.196,.064,.070,-.013),(.369,.082,.091,-.011)):
        def strap(t,dr):
            lift=np.clip(1.7*ca,0,1) if metal else 0.
            return (shaft(y+t,r+dr,d+dr,z)+Y*.009*ca
                    +lift*(.004*X*sa+Z*(.011+.006*np.maximum(ca,0)**10)))
        m.panel([strap(-.014,-.005),strap(-.011,.001),strap(.011,.001),
                 strap(.014,-.005)],n,HIDE)
        clasp=X*(origin+side*(r+.003))+Y*y+Z*z
        for s in (-1,1):
            m.lathe(clasp+Y*s*.012,Z,[(-.014,.0025),(.014,.0025)],BRASS if w else IRON,5)
            m.lathe(clasp+Z*s*.013,Y,[(-.012,.0025),(.012,.0025)],BRASS if w else IRON,5)
        rivet(m,clasp+X*.002*side,X*side,.0036,STEEL)


def belt(m,w,kind,variant):
    m.joint=0
    a=np.linspace(0,tau,45)[:,None]
    n=X*np.sin(a)+Z*np.cos(a)
    r=.191 if w else .209
    def band(y,d):
        return X*np.sin(a)*(r+d)+Z*(np.cos(a)*(r-.04+d)+.004)+Y*(1.045+y+.008*np.sin(a))
    m.panel([band(-.022,-.009),band(-.024,.001),band(-.021,.004),
             band(.021,.004),band(.024,.001),band(.02,-.01)],n,HIDE)
    for j in range(2,43,2):
        rivet(m,band(0,.003)[j],n[j],.004)
    c=band(0,.008)[0]
    for s in (-1,1):
        m.lathe(c+s*X*.03,Y,[(-.027,.004),(.027,.004)],BRASS,8)
        m.lathe(c+s*Y*.024,X,[(-.032,.004),(.032,.004)],BRASS,8)
    m.lathe(c+.004*Z,X,[(-.031,.003),(.007,.003)],BRASS,8)
    # Scabbard hangs off the left hip, raked back to clear the rear leg.
    long=kind=='swordsman'
    length=(.89 if w else .77) if long else .31
    mouth=X*(r+.025)+Y*1.036
    d=unit(np.array([.09,-1,-.58 if long else -.26]))
    shape=.54 if long else .7
    radius=.033 if long else .026
    m.lathe(mouth,d,[(0,radius),(.06,radius),(.7*length,.024),(length,.011)],HIDE,18,shape,X)
    for off,rr in ((.004,radius),(.077,radius),(.153,radius-.003),(length-.017,.012)):
        m.lathe(mouth+off*d,d,[(-.008,rr),(-.005,rr+.003),(.006,rr+.003),(.009,rr)],BRASS,16,shape,X)
    m.lathe(mouth+length*d,d,[(-.016,.014),(.009,.012),(.018,.005),(.02,.0006)],IRON,16,shape,X)
    for j,t in ((9,.077),(13,.153)):
        strip(m,np.linspace(band(.018,.006)[j],mouth+t*d+.014*X,4),.024,X,HIDE)
        rivet(m,band(.017,.008)[j],n[j],.0045)
    if not long:
        m.lathe(mouth,d,[(-.133,.022),(-.109,.015),(-.01,.013)],HIDE,12)
        side=unit(np.cross(X,d))
        front=np.cross(d,side)
        for t in (-.11,-.022):
            m.lathe(mouth+t*d,d,[(-.005,.014),(-.003,.018),(.003,.018),(.005,.013)],BRASS,12)
        a=np.linspace(0,14*pi,78)[:,None]
        n=side*np.cos(a)+front*np.sin(a)
        p=mouth+(-.107+.080*a/(14*pi))*d+(.0155-.0018*a/(14*pi))*n
        m.panel([p-.003*d-.0015*n,p+.0015*n,p+.003*d-.0015*n],n,HIDE)
        m.lathe(mouth-.13*d,d,[(-.013,.0005),(-.01,.019),(.012,.02),(.019,.015)],IRON,14)
        rosette(m,mouth-.13*d+.0195*front,front,-d,.011,5,BRASS)
        m.lathe(mouth-.008*d,side,[(-.057,.001),(-.054,.009),(-.046,.006),
                                    (0,.011),(.046,.006),(.054,.009),(.057,.001)],IRON,10)


def quiver(m):
    m.joint=2
    c=np.array([.10,1.50,-.19])
    d=unit(np.array([.23,.42,0]))
    u=np.cross(Z,d)
    m.lathe(c,d,[(-.474,.01),(-.468,.047),(-.408,.048),(-.033,.063),
                 (0,.064),(0,.057),(-.117,.055)],HIDE,28)
    for t,r in ((-.448,.049),(-.065,.064),(-.013,.066)):
        m.lathe(c+t*d,d,[(-.008,r-.004),(-.006,r),(.006,r),(.007,r-.002)],BRASS,20)
    for i in range(9):
        p=c+(.04 if i<7 else .015)*(cos(2.69*i)*u+sin(2.69*i)*Z)
        e=unit(d+1.3*(p-c))
        end=p+(.15+.029*sin(i*7.6))*e
        m.lathe(end,e,[(-.25,.004),(.012,.004)],WOOD,7)
        for t in (-.106,-.009):
            m.lathe(end+t*e,e,[(-.004,.0038),(-.003,.005),(.004,.005),(.005,.0038)],HIDE,7)
        for ang in (0,2.094,4.189):
            v=cos(ang+i)*u+sin(ang+i)*Z
            wing=[[end-t*e+v*.003,end-(t+delta)*e+v*height]
                  for t,delta,height in ((.106,-.002,.004),(.083,-.006,.011),
                                         (.044,-.004,.016),(.013,.001,.017))]
            for side in (-1,1):
                m.panel(wing,side*np.cross(e,v),HIDE if i%2 else STEEL)


class Cloth:
    """How far the coat stands off the spine, all the way round, so that plate and leather can be laid on it."""
    HEIGHTS = np.linspace(.96,1.46,26)
    ANGLES = np.linspace(-pi,pi,73)

    def __init__(self,army,kind,folder=None):
        from pathlib import Path
        folder=Path(folder) if folder else Path(__file__).resolve().parents[2]/'unreal/Strand/Content/StrandData'
        raw=(folder/f'{army}_{kind}_coat.smesh').read_bytes()
        count,_=np.frombuffer(raw,'<u4',2,4)
        v=np.frombuffer(raw,'<f4',int(count)*17,12).reshape(-1,17)
        main=v[np.arange(len(v)),8+v[:,12:16].argmax(1)].astype(int)
        p=v[np.isin(main,(0,1,2)) & (np.abs(v[:,0])<.235),:3]
        angle,far=np.arctan2(p[:,0],p[:,2]),np.hypot(p[:,0],p[:,2])
        grid=np.full((len(self.HEIGHTS),len(self.ANGLES)),np.nan)
        for i,y in enumerate(self.HEIGHTS):
            for j,a in enumerate(self.ANGLES):
                near=(np.abs(p[:,1]-y)<.022) & (np.abs((angle-a+pi)%tau-pi)<.10)
                if near.any():
                    grid[i,j]=np.percentile(far[near],88)
        for row in grid:
            known=np.isfinite(row)
            if known.any():
                row[~known]=np.interp(self.ANGLES[~known],self.ANGLES[known],row[known],period=tau)
        good=np.isfinite(grid[:,0])
        for j in range(grid.shape[1]):
            grid[:,j]=np.interp(self.HEIGHTS,self.HEIGHTS[good],grid[good,j])
        # Plate bridges the folds instead of following each of them.
        for _ in range(5):
            around=np.concatenate((grid[:,-2:-1],grid,grid[:,1:2]),1)
            grid=np.maximum(grid*.4+.3*(around[:,:-2]+around[:,2:]),grid-.002)
        self.grid=grid

    def __call__(self,y,a,off=0.):
        """Points on the coat at heights y and angles a (0 is the front, positive to his left)."""
        y,a,off=np.broadcast_arrays(*(np.asarray(q,float) for q in (y,a,off)))
        if y.ndim==2:
            y,a,off=y[:,0],a[:,0],off[:,0]
        i=np.clip((y-self.HEIGHTS[0])/(self.HEIGHTS[1]-self.HEIGHTS[0]),0,len(self.HEIGHTS)-1.001)
        j=((a+pi)%tau)/(self.ANGLES[1]-self.ANGLES[0])
        j=np.minimum(j,len(self.ANGLES)-1.001)
        i0,j0=i.astype(int),j.astype(int)
        u,v=i-i0,j-j0
        g=self.grid
        r=(g[i0,j0]*(1-u)+g[i0+1,j0]*u)*(1-v)+(g[i0,j0+1]*(1-u)+g[i0+1,j0+1]*u)*v+off
        return np.stack((r*np.sin(a),y,r*np.cos(a)),-1)


def follow_spine(m,start):
    """Weight what was added since start to the pelvis, waist and ribs, as the shoulder straps are."""
    for v in m.vertices[start:]:
        y=v[:,1]
        v[:,8:12]=[2,1,0,0]
        v[:,12]=np.clip((y-1.11)/.18,0,1)
        v[:,14]=np.clip((1.12-y)/.12,0,1)
        v[:,13]=1.-v[:,12]-v[:,14]
        v[:,15]=0


def breastplate(m,w,kind,variant,cloth):
    """A swordsman's plate. The full one runs from the throat to the waist. The half plate covers the belly and leaves his badge free."""
    shell,trim=fittings(w,kind,variant)
    start=len(m.vertices)
    m.joint=2
    full=variant==0
    a=np.linspace(-1.42,1.42,41)[:,None]
    n=X*np.sin(a)+Z*np.cos(a)
    top=1.425 if full else 1.235
    low=1.085
    def at(t,off):
        # The neck and arm openings are cut away, and the lower edge rises over the hips.
        if full:
            upper=top-.030*np.exp(-(a/.30)**2)-.150*np.clip((np.abs(a)-.62)/.80,0,1)**1.4
        else:
            upper=top+.030*np.exp(-(a/.34)**2)-.040*np.clip((np.abs(a)-.7)/.72,0,1)
        lower=low+.012*np.cos(a*2)-.012*np.exp(-(a/.22)**2)
        y=lower+(upper-lower)*t
        # A keel down the middle and a swell over the ribs throw a point outwards.
        keel=.017*np.exp(-np.abs(a)*5.2)*np.sin(pi*min(max(t,.02),.98))**.6
        swell=.013*np.sin(pi*t)
        return cloth(y,a,.008+off)+n*(keel+swell)
    rows=[at(0,-.010),at(.012,.004),at(.05,.002)]+[at(t,0) for t in np.linspace(.1,.9,11)]+[at(.95,.002),at(.988,.005),at(1,-.010)]
    m.panel(rows,n,shell)
    for t in (.018,.982):
        m.panel([at(t-.011,.003),at(t,.0075),at(t+.011,.003)],n,trim)
    for i in range(3,39,5 if w else 7):
        rivet(m,at(.055,.004)[i],n[i],.0044,trim)
    if full:
        # Pressed flutes fan out from the waist.
        for i in (12,16,24,28):
            path=np.array([at(t,.0012)[i+int(round((i-20)*.35*t))] for t in np.linspace(.16,.74,7)])
            strip(m,path,[.004,.006,.007,.007,.007,.006,.003],n[i],POLISHED,.0022)
    # Two belts close it behind his back.
    for y in ((1.17,1.31) if full else (1.17,)):
        b=np.linspace(1.36,tau-1.36,25)[:,None]
        nb=X*np.sin(b)+Z*np.cos(b)
        def belt_at(dy,off):
            return cloth(y+dy,b,off)
        m.panel([belt_at(-.013,.001),belt_at(-.011,.006),belt_at(.011,.006),belt_at(.013,.001)],nb,HIDE)
        for s in (-1,1):
            i=1 if s<0 else 23
            rivet(m,belt_at(0,.007)[i],nb[i],.0055,trim)
    follow_spine(m,start)


def coat_of_plates(m,w,variant,cloth):
    """Small plates riveted inside a spearman's own coat: only the nail heads show, in threes, and his colours stay in sight."""
    start=len(m.vertices)
    m.joint=2
    pins=BRASS if (w and variant==0) else STEEL
    for row,y in enumerate(np.arange(1.075,1.40,.043)):
        reach=1.45-.55*np.clip((y-1.30)/.10,0,1)
        for face in (0,pi):
            for a in np.arange(-reach+.07*(row%2),reach,.17):
                if abs(a)<.05 and face==0:
                    continue
                n=unit(X*sin(a+face)+Z*cos(a+face))
                for da in ((-.026,.026) if variant==0 else (0.,)):
                    m.lathe(cloth(y,a+face+da,.0005),n,[(0,.0046),(.0030,.0034),(.0042,.0004)],pins,5)
    # The coat is laced up the front between two leather edges.
    y=np.linspace(1.075,1.375,9)
    for s in (-1,1):
        path=cloth(y,np.full(9,.055*s),.002)
        strip(m,path,.015,Z,HIDE,.0024)
    for i in range(8):
        for s in (-1,1):
            p,q=cloth(y[i],.05*s,.006),cloth(y[i+1],-.05*s,.006)
            m.lathe(p,unit(q-p),[(0,.0018),(float(np.linalg.norm(q-p)),.0018)],BUFF,5)
    follow_spine(m,start)


def aventail(m,w,variant):
    """A curtain of mail from the helmet over a spearman's neck and shoulders. It hangs open under the chin."""
    m.joint=4
    def hang(a,t,inside=0.):
        out=np.sin(a)[:,None]*X+np.cos(a)[:,None]*Z
        wide=.110+.024*t+.034*t*t-inside
        return out,out*wide*np.array([1,1,1.06])+(1.684-.132*t-.016*t*abs(np.sin(a)))[:,None]*Y-.004*Z
    def bind(before,t):
        # The top row turns with the head, the lowest lies on the shoulders.
        for v in m.vertices[before:]:
            v[:,8:12]=[4,2,0,0]
            v[:,12:16]=0
            v[:,12],v[:,13]=1-t,t
    rows,count=15,68
    for j in range(rows):
        t=j/(rows-1)
        a=.86+(tau-1.72)*(np.arange(count)+.5*(j%2))/count
        a=a[a<=tau-.86]
        out,c=hang(a,t)
        across=np.cos(a)[:,None]*X-np.sin(a)[:,None]*Z
        before=len(m.vertices)
        links(m,c,.93*across+(.36 if j%2 else -.36)*out,unit(Y-.30*t*out),.0076,
              lambda i: STEEL if (w and i%6==0) else IRON)
        bind(before,t)
    a=np.linspace(.88,tau-.88,41)
    down=np.linspace(0,.97,6)
    before=len(m.vertices)
    sheet=np.array([hang(a,t,.0055)[1] for t in down])
    lining(m,sheet,np.broadcast_to(np.sin(a)[:,None]*X+np.cos(a)[:,None]*Z,sheet.shape))
    bind(before,0.)
    skin=m.vertices[-1]
    share=np.repeat(down,len(a))
    skin[:,12],skin[:,13]=1-share,share


def jack(m,w,variant,cloth):
    """An archer wears no plate that could catch the string: a quilted leather jack, a hood on his shoulders, a bracer on the bow arm."""
    start=len(m.vertices)
    m.joint=2
    if variant!=1:
        for face in (0,pi):
            a=np.linspace(-1.05,1.05,31)[:,None]
            n=X*np.sin(a+face)+Z*np.cos(a+face)
            def at(y,off):
                quilt=.0026*np.abs(np.cos(a*11))
                return cloth(y-.075*np.clip((np.abs(a)-.55)/.5,0,1)*np.clip((y-1.28)/.13,0,1),a+face,.004+off+quilt)
            ys=np.linspace(1.10 if variant==0 else 1.21,1.415,10)
            m.panel([at(ys[0],-.008)]+[at(y,0) for y in ys]+[at(ys[-1]+.003,-.008)],n,BUFF if variant==0 else HIDE)
            for y in (ys[0]+.006,ys[-1]-.006):
                m.panel([at(y-.007,.001),at(y,.004),at(y+.007,.001)],n,HIDE)
        for s in (-1,1):
            for y in (1.17,1.26):
                q=np.linspace(.98,pi-.98,9)*s
                strip(m,cloth(np.full(9,y),q,.006),.016,X*np.sin(q)[:,None]+Z*np.cos(q)[:,None],HIDE,.002)
    follow_spine(m,start)
    if variant!=2:
        # A hood thrown back: a cowl over the shoulders and a slack roll behind the neck.
        m.joint=2
        a=np.linspace(0,tau,49)[:,None]
        n=X*np.sin(a)+Z*np.cos(a)
        fold=.006*np.cos(7*a+variant)+.004*np.cos(12*a+2.1)
        ease=0. if w else .028
        def cowl(y,rx,rz,f=1.):
            # It lies lower at the breast and over the arms, and slumps into a roll at the nape.
            front,back=np.maximum(np.cos(a),0)**2,np.maximum(-np.cos(a),0)**2
            wide=np.clip((rx-.10)/.11,0,1)
            rz=rz+ease*np.clip((rx-.095)/.05,0,1)
            return (X*np.sin(a)*(rx+f*fold)+Z*(np.cos(a)*(rz+f*fold)-.008-.020*back)
                    +Y*(y-wide*(.052*np.sin(a)**2+.030*front)+f*.5*fold+.010*back))
        m.panel([cowl(1.446,.206,.150),cowl(1.450,.216,.160,1.5),cowl(1.462,.214,.158,1.5),cowl(1.486,.190,.146,1.4),
                 cowl(1.508,.156,.134,1.2),cowl(1.522,.126,.124),cowl(1.536,.110,.117),cowl(1.541,.099,.106,.8),
                 cowl(1.533,.090,.096,.6),cowl(1.512,.084,.088,.4)],n+.7*Y,BUFF)
    # The bracer, on the arm that holds the bow.
    el,wr=np.array([.35929313,1.2184327,-.02]),np.array([.49083725,1.0131373,.015])
    axis=unit(wr-el)
    m.joint=6
    m.lathe(el,axis,[(.070,.052),(.074,.0595),(.110,.0575),(.170,.0505),(.215,.0465),(.219,.041)],HIDE,22)
    for t,r in ((.095,.0605),(.150,.0555),(.200,.050)):
        m.lathe(el+t*axis,axis,[(-.007,r-.004),(-.005,r),(.005,r),(.007,r-.004)],BUFF,22)
        side=unit(np.cross(axis,Z))
        rivet(m,el+t*axis+side*r,side,.0045,BRASS if w else STEEL)


def wear(m,seed):
    """Give each panel a distinct section of the hammered and rolled stock."""
    rng=np.random.default_rng(seed)
    # Only change armour plates. The brass fillets and hide stitches
    # already have patterns aligned with their edges.
    for panel in m.vertices:
        if len(panel)<50:
            continue
        uv=panel[:,6:8]
        tile=IRON if uv[0,1]>=IRON[1]-1e-5 and uv[0,0]>=IRON[0]-1e-5 else STEEL
        limits=np.array(tile).reshape(2,2)
        if np.any(uv<limits[0]-1e-5) or np.any(uv>limits[1]+1e-5):
            continue
        # Crop thin bands much more tightly in V to keep the same size
        # of scratches on a rolled lip and the bowl of a helmet.
        span=limits[1]-limits[0]
        local=(uv-limits[0])/span
        step=np.flatnonzero(np.abs(np.diff(local[:,1]))>1.e-5)
        if not len(step):
            continue
        width=int(step[0])+1
        if width<2 or len(panel)%width:
            continue
        xyz=panel[:,:3].reshape(-1,width,3)
        length=[np.max(np.linalg.norm(np.diff(xyz,axis=ax),axis=-1).sum(axis=ax)) for ax in (1,0)]
        crop=np.clip(np.array(length)/[.48,.43],.065,.98)
        # Alternate plate rolling directions and starting points.
        if rng.integers(2):
            local=1-local
        uv[:]=limits[0]+span*(local*crop+rng.random(2)*(1-crop))


def build(army,kind,variant,folder=None):
    """What a man fights with decides what he wears. A swordsman stands in front in plate, a spearman has mail and a
    riveted coat with his spear arm free, and an archer has leather and cloth so that nothing catches the string."""
    m=Weapon(4)
    w=army=='wardens'
    cloth=Cloth(army,kind,folder)
    helm(m,w,kind,variant)
    if kind!='archer':
        collar(m,w,kind,variant)
    for side in (-1,1):
        light=(kind=='archer' and variant!=2) or (kind=='spearman' and side<0 and variant!=1)
        shoulder(m,side,w,kind,variant,light)
        boots(m,side,w,kind,variant)
    if kind!='archer':
        mail(m,w)
    if kind=='swordsman' and variant!=2:
        breastplate(m,w,kind,variant,cloth)
    if kind=='spearman':
        if variant!=1:
            coat_of_plates(m,w,variant,cloth)
        if variant!=2:
            aventail(m,w,variant)
    if kind!='swordsman' or variant==2:
        straps(m,w,kind,variant)
    else:
        tassets(m,w,kind)
    belt(m,w,kind,variant)
    if kind=='archer':
        jack(m,w,variant,cloth)
        quiver(m)
    wear(m,1300+100*int(w)+10*len(kind)+variant)
    return data(m)
