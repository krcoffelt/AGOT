"""Close archery equipment in first-person camera space, in metres.

The first 17 skin slots remain intact for the army. 17..31 drive the two
hands, two sleeves, the arrow, eight bending limb stations and two half strings.
The finger rig adds phalanges after this palette.
"""
import math
import numpy as np

if __package__:
    from . import close_weapons as kit
else:
    import close_weapons as kit

X, Y, Z = np.eye(3)
WOOD = (.153, .02, .209, .98)
BONE = (.51, .04, .52, .93)
GRIP, PULL, ARROW, RIGHT = 17, 18, 19, 20
LIMBS, STRINGS, LEFT = 21, 29, 31
EYE = np.array([0,1.61,-.22])/1.05
WRISTS = (.034*X-.088*Z, -.038*X-.087*Z)
NOCK_Y = .022
SHELF = .071
R = kit.unit


def rotation(a, angle):
    c, s = np.cos(angle), np.sin(angle)
    return np.eye(3)*c + (1-c)*np.outer(a,a) + s*np.cross(np.eye(3),a)


def basis(axis):
    z = R(axis)
    x = R(np.cross(Y,z))
    return np.column_stack((x,np.cross(z,x),z))


def bow_size(pale):
    return np.linspace(.124, .872 if pale else .79, 5)


def limb(mesh, pale, side, index):
    stations = bow_size(pale)
    h = stations[-1]
    start = len(mesh.vertices)
    # Crown of the stave in pale sapwood over a darker belly. Split the brass
    # strips along the lamination so highlights follow the cambered surface.
    t = np.linspace(0, 1, 73)
    y = .104+(h-.104)*t
    half = np.interp(t,[0,.09,.4,.73,.96,1],[.017,.022,.019,.013,.007,.006])
    depth = np.interp(t,[0,.1,.5,1],[.017,.014,.012,.007])
    def shape(a, lift=0):
        normal = np.cos(a)[:,None]*X+np.sin(a)[:,None]*Z
        p = (np.outer(y*side,Y)[:,None] +
             (half[:,None,None]+lift)*np.cos(a)[None,:,None]*X +
             (depth[:,None,None]+lift)*np.sin(a)[None,:,None]*Z)
        return p,normal
    for angle, tile in [(0, WOOD),(math.pi, (.082,.005,.13,.995))]:
        p,n = shape(np.linspace(angle,angle+math.pi,22))
        mesh.panel(p,n,tile)
    for angle in (0, math.pi, math.pi*1.5):
        p,n = shape(np.linspace(angle-.048,angle+.048,4),.00032)
        mesh.panel(p,n,kit.BRASS)
    # Diamond-shaped marquetry tapering to a silvered horn nock.
    for i in range(8):
        q = np.linspace(0,1,23)
        qy = .177+.052*i+.051*q
        w = .0083*(1-.052*i)*(1-abs(2*q-1))
        width = np.interp(qy,y,half)
        thickness = np.interp(qy,y,depth)
        for s in [-1,1]:
            xx = s*w[:,None] + np.array([-.00073,.00073])
            zz = -.00079-thickness[:,None]*np.sqrt(1-(xx/width[:,None])**2)
            mesh.panel(xx[...,None]*X+np.outer(qy*side,Y)[:,None]+zz[...,None]*Z,
                       -Z,kit.BRASS)
    for loc in (.127,.141,.157,h-.124,h-.112,h-.027):
        w = float(np.interp(loc,y,half))+.002
        d = float(np.interp(loc,y,depth))+.002
        mesh.lathe(loc*side*Y,Y,[(-.005,w-.003),(-.003,w),(.003,w),(.005,w-.003)],
                   kit.BRASS,22,d/w,X)
    mesh.lathe(h*side*Y,side*Y,[(-.023,.009),(-.006,.009),(-.002,.006),
               (.002,.006),(.004,.008),(.018,.007),(.031,.0005)],kit.IRON,22)
    # The two adjacent stations influence the same ring even at a UV seam.
    # Keep the radial coordinates at each station and interpolate their centres.
    joints = np.r_[GRIP, np.arange(LIMBS+index*4,LIMBS+index*4+4)]
    for vertices in mesh.vertices[start:]:
        along = side*vertices[:,1].copy()
        k = np.clip(np.searchsorted(stations,along)-1,0,3)
        a = np.clip((along-stations[k])/(stations[k+1]-stations[k]),0,1)
        vertices[:,8],vertices[:,9] = joints[k],joints[k+1]
        vertices[:,12],vertices[:,13] = 1-a,a


def arrow(mesh):
    mesh.joint = ARROW
    mesh.lathe(np.zeros(3),Z,[(0,.003),(.016,.0047),(.73,.0043),(.744,.003)],WOOD,18)
    for t in [.012,.042,.16,.714]:
        mesh.lathe(t*Z,Z,[(-.004,.0044),(-.003,.0054),(.003,.0054),(.004,.0044)],kit.BRASS,14)
    mesh.lathe(.727*Z,Z,[(-.018,.005),(-.016,.0065),(.009,.005),
                         (.019,.011),(.042,.008),(.097,.0001)],kit.IRON,6)
    # Three vanes with parted barbs following the twist of the shaft.
    for k in range(3):
        a = math.tau*k/3
        for j in range(19):
            t = (j+np.array([0,.48,.93]))/19
            width = .003+.014*(1-t**2)
            out = np.cos(a+.17*t)[:,None]*X + np.sin(a+.17*t)[:,None]*Y
            normal = np.cross(out,Z)
            root = np.outer(.05+.102*t,Z)+.0044*out
            tip = root+width[:,None]*(out-.69*Z)
            for s in (1,-1):
                mesh.panel(np.stack((root,tip),1)+s*.00024*normal[:,None],
                           s*normal[:,None], BONE if k else kit.BRASS)


def string(mesh, joint):
    # Unit length, stretched exactly from the serving to the limb nock in pose().
    mesh.joint = joint
    mesh.lathe(np.zeros(3),Y,[(0,.00155),(1,.00155)],BONE,10)
    for a,b in [(0,.073),(.953,1)]:
        mesh.lathe(np.zeros(3),Y,[(a,.0024),(b,.0024)],kit.HIDE,12)
    for t in [.009,.065,.964]:
        mesh.lathe(np.zeros(3),Y,[(t,.0026),(t+.005,.0026)],kit.BRASS,12)


def build(g,skin,name,view,faces):
    pale = name.startswith('wardens')
    bow = kit.Weapon(GRIP)
    bow.lathe(np.zeros(3),Y,[(-.134,.014),(-.095,.018),(-.063,.017),
              (.041,.016),(.059,.018),(.067,.014),(.116,.017),(.134,.016)],kit.HIDE,32)
    for loc in (-.117,-.091,.058,.111):
        bow.lathe(Y*loc,Y,[(-.006,.016),(-.004,.019),(.004,.019),(.006,.016)],kit.BRASS)
    for t in np.linspace(-.078,.048,13):
        bow.lathe(t*Y,Y,[(-.002,.015),(.0001,.0176),(.002,.015)],kit.HIDE,22)
    bow.lathe(Y*.062,-X,[(.011,.007),(.027,.005),(.029,.001)],kit.IRON,16)
    for index,side in enumerate((1,-1)):
        limb(bow,pale,side,index)
        string(bow,STRINGS+index)
    arrow(bow)
    arms = kit.Weapon(GRIP)
    for i,joint in enumerate((GRIP,PULL)):
        arms.joint = joint
        if i:
            kit.gauntlet(arms,np.zeros(3),Y,WRISTS[i],False,string=True)
        else:
            kit.gauntlet(arms,np.zeros(3),Y,WRISTS[i],True)
        arms.joint = (LEFT,RIGHT)[i]
        axis = R(np.array([-.26 if not i else .43,.3,1.]))
        kit.vambrace(arms,-.275*axis,np.zeros(3),1 if not i else -1)
        # Extend the padded sleeve past the near plane, behind the elbow cop.
        arms.lathe(np.zeros(3),axis,[(-.78,.082),(-.39,.071),(-.35,.067),
                   (-.326,.071),(-.31,.067),(-.286,.07),(-.248,.061)],kit.HIDE,30)
        arms.lathe(np.zeros(3),axis,[(-.312,.061),(-.295,.074),(-.265,.071),
                   (-.241,.065),(-.237,.061)],kit.IRON,28)
    return kit.data(arms),kit.data(bow),arms

def smooth(a,b,x):
    u = min(1,max(0,(x-a)/(b-a)))
    return u*u*(3-2*u)


def stations_for(side, stations, pull, pale):
    # Tilt each segment by its bending compliance. The unknown load is
    # constrained by the inextensible string length on either side of the nock.
    rest = np.array([.051,.155,.281,.177] if pale else [.082,.245,.386,-.178])
    flex = np.array([.23,.51,.78,1.06])
    lengths = np.diff(stations)
    def solve(load, draw):
        angles = rest + load*flex
        y = side*(stations[0]+np.cumsum(lengths*np.cos(angles)))
        z = -np.cumsum(lengths*np.sin(angles))
        return math.hypot(y[-1]-SHELF,z[-1]+draw),y,z,angles
    length = solve(0,.185)[0]
    low,high = -.15,1.2
    for _ in range(17):
        mid = .5*(low+high)
        if solve(mid,pull)[0]>length: low = mid
        else: high = mid
    return solve(.5*(low+high),pull)


def pose(row, t, clip, pale):
    active = clip == 'Attack'
    # Keep the .62 hold safely on the fully drawn side of the two
    # neighbouring samples, even with linear interpolation of palette rows.
    draw = smooth(.005,.591,t) if active else 0.
    loose = smooth(.626,.663,t) if active else 0.
    raise_bow = draw*(1-smooth(.692,.928,t))
    effort = draw*(1-loose)
    release = max(0.,t-.663) if active else 0.
    kick = math.exp(-31*release)*math.sin(110*release)
    wave = math.sin(t*math.tau)
    step = 0. if active else .036 if clip=='Run' else .018 if clip=='Walk' else .0034
    drop = .83*smooth(.02,.82,t) if clip=='Death' else 0.
    # Local pivot at the leather grip. A little cant keeps the upper limb
    # out of the crosshair. The right hand anchors at the cheek at full draw.
    grip = EYE + kit.interpolate(np.array([.047,-.184,.612]),np.array([.054,-.148,.683]),raise_bow)
    grip += X*(wave*step)+Y*(math.sin(2*t*math.tau)*step-drop)+Z*(.009*kick)
    # At full draw the shaft lies along the line from the bow to where the eye looks, 25 m out.
    bow = (rotation(Y,.794-.7954*raise_bow) @ rotation(X,-.034+.0302*raise_bow+.016*kick) @
           rotation(Z,-.55+.44*raise_bow+wave*step))
    def set_bone(joint, r, p):
        row[joint,:,:3] = r
        row[joint,:,3] = p
    set_bone(GRIP,bow,grip)
    pull = .185+(.492 if pale else .48)*effort-.021*kick
    shelf = -.022*X+SHELF*Y
    nock = shelf - Z*pull
    stations = bow_size(pale)
    for index,side in enumerate((1,-1)):
        length, y, z, angles = stations_for(side,stations,pull,pale)
        for j,(height,depth,theta) in enumerate(zip(y,z,angles)):
            pivot = Y*height + Z*depth
            a = .5*(theta+angles[j+1]) if j<3 else theta
            turn = bow @ rotation(X,-side*a)
            at = grip + bow @ pivot
            set_bone(LIMBS+4*index+j,turn,at-turn@(side*Y*stations[j+1]))
        string = pivot-nock
        across = R(np.cross(string,Z))
        tangent = np.column_stack((across,string,R(np.cross(across,string))))
        set_bone(STRINGS+index,bow@tangent,grip+bow@nock)
    reload = smooth(.778,.92,t) if active else 0.
    flight = smooth(.66,.693,t) if active else 0.
    reset = flight*(1-reload)
    ready = grip + bow@nock
    # After the arrow clears the rest, hand off to the battle projectile.
    # Collapse the proxy off sight, then nock a fresh shaft from below.
    axis = ready+bow@Z*(1.12*flight*(1-smooth(.711,.734,t))) - Y*(.27*reset)
    size = 1.-smooth(.674,.698,t)+smooth(.751,.778,t) if active else 1.
    set_bone(ARROW,bow*max(.0005,size),axis)
    hand = ready-bow@Y*NOCK_Y
    if active:
        anchor = grip+bow@(shelf-Y*NOCK_Y-Z*.676)
        rest = hand - Y*(.27*reset)
        hand = kit.interpolate(anchor,rest,smooth(.698,.843,t)) if t>.625 else hand
        hand -= X*(.062*loose*(1-reload))
    set_bone(PULL,bow,hand)
    for i,origin in enumerate((grip,hand)):
        wrist = origin+bow@WRISTS[i]
        shoulder = EYE + np.array([.26 if not i else -.255,-.255,-.109])
        original = R(np.array([-.26 if not i else .43,.3,1.]))
        frame = basis(wrist-shoulder) @ basis(original).T
        set_bone((LEFT,RIGHT)[i],frame,wrist)


def animate(arms, matrices, clip, role):
    out = np.empty((len(matrices),32,3,4),'<f4')
    assert matrices.shape[1:]==(17,3,4)
    out[:,:17] = matrices
    for row,t in zip(out,np.linspace(0,1,len(out))):
        pose(row,t,clip,role.startswith('wardens'))
    assert np.isfinite(out).all()
    return out

