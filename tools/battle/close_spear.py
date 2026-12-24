"""First-person ash spear and partisan, on the same grip and shield rig as the swords."""
import numpy as np

if __package__:
    from .close_weapons import (Weapon, data, unit, vambrace, upper_sleeve, shield,
                                gauntlet, stud, TAU, BLADE, BRASS, HIDE, WOOD, IRON)
else:
    from close_weapons import (Weapon, data, unit, vambrace, upper_sleeve, shield,
                               gauntlet, stud, TAU, BLADE, BRASS, HIDE, WOOD, IRON)


def frame(along, up):
    """Orthonormal basis with columns X (across the fist), Y and Z (haft)."""
    z = unit(along)
    y = unit(np.cross(z, up))
    return np.stack((np.cross(y, z), y, z), axis=-1)


def spear(mesh, grip, basis, pale):
    x, y, axis = basis.T
    at = lambda t: grip + t * axis
    # The grain follows the length of one continuous piece of ash. A second
    # radius near the grip eases into a slight swelling under the leather.
    def radial(a):
        return np.cos(a)[..., None] * x + np.sin(a)[..., None] * y

    def taper(profile, material):
        p = np.array(profile)
        ring = radial(np.linspace(0., TAU, 41))
        length = (p[:, 0] - p[0, 0]) / np.ptp(p[:, 0])
        uv = np.stack(np.meshgrid(np.linspace(0, 1, len(ring)), length), -1)
        q = grip + p[:, 0, None, None]*axis + p[:, 1, None, None]*ring
        mesh.panel(q, ring, material, uv)

    taper([(-.98,.014),(-.74,.016),(-.32,.0165),(-.2,.014),(.32,.014),
           (.39,.0178),(.75,.0175),(1.42,.0158),(1.55,.014)], WOOD)
    # Drawn steel butt shoe and its clinching pin.
    mesh.lathe(grip, axis, [(-1.046,.0002),(-1.012,.011),(-.978,.017),
                            (-.94,.017),(-.937,.013)], IRON)
    adorn = BRASS if pale else IRON
    taper([(-.28,.016),(-.27,.018),(-.14,.016),(.14,.016),(.33,.018),(.35,.017)], HIDE)
    # Each wrap has a turned lip. The offset down the shaft follows the
    # winding instead of painting rings in a straight line around the grip.
    def wind(start, stop, turns, radius, half_width, tile, direction=1):
        t = np.linspace(0, 1, 32*turns+1)
        dr = radial(direction*TAU*turns*t)
        slope = np.interp(t, [0,.23,.7,1], [.002,0.,0.,.002]) if tile == HIDE else np.zeros_like(t)
        p = np.stack([grip + np.outer(start + (stop-start)*t + shift*half_width, axis)
                      + dr*(radius + slope + dh*half_width).reshape(-1, 1)
                      for shift, dh in [(-1,-.24),(-.68,.03),(-.19,.26),(.4,.28),(.92,-.24)]], axis=1)
        mesh.panel(p, dr[:,None], tile)

    wind(-.269,.332,34,.0165,.0055,HIDE)
    for z in (-.27,.34):
        mesh.lathe(at(z), axis, [(-.017,.016),(-.014,.019),(-.01,.021),
                                  (.01,.021),(.013,.019),(.014,.016)], IRON,32)
        for d in [-.009,.009]:
            mesh.lathe(at(z+d), axis, [(-.002,.020),(-.001,.0218),(.001,.0218),(.002,.020)], BRASS)
        for normal in radial(np.arange(8)*TAU/8):
            stud(mesh,at(z)+.021*normal,normal,.0028)
    for z, span in [(.39,.067),(1.17,.13)]:
        mesh.lathe(at(z),axis,[(0,.016),(.004,.019),(span-.004,.019),(span,.016)],HIDE,32)
        wind(z+.005,z+span-.005,5 if pale else 3,.0192,.0026,adorn)
        if not pale:
            wind(z+.005,z+span-.005,3,.0192,.0026,BRASS,-1)

    # Faceted socket, iron langets and brass rivets secure the head to the shaft.
    mesh.lathe(grip,axis,[(1.30,.014),(1.31,.023),(1.35,.023),(1.46,.018),
                         (1.488,.015),(1.51,.016),(1.545,.009),(1.545,.0001)],IRON,16)
    for z, r in [(1.311,.023),(1.345,.023),(1.467,.018),(1.50,.017)]:
        mesh.lathe(at(z),axis,[(-.005,r-.002),(-.003,r+.001),(.002,r+.002),(.005,r-.002)],BRASS,24)
    # Roll each blade to catch light along its fuller when seen from the hand.
    edge = unit(.90*x - .43*y)
    face = np.cross(axis, edge)
    for s in (-1,1):
        for z in [1.371,1.414]:
            stud(mesh,at(z)+s*.020*face,s*face,.0048)
        sections = [(1.079,.001),(1.102,.006),(1.127,.008),(1.301,.011),(1.32,.014)]
        for a,b in [(-1,-.79),(-.79,.79),(.79,1)]:
            mesh.panel([[at(z)+s*face*(.019-.003*abs(q)**4)+edge*w*q
                         for q in (a,b)] for z,w in sections],s*face,IRON)
        for z in (1.119,1.152):
            stud(mesh,at(z)+s*.019*face,s*face,.0034)

    # Broad leaf blade for the Blacks, a shouldered hook on the Greens' partisan.
    q = np.array([0,.05,.13,.215,.32,.46,.59,.72,.84,.92,.98,1.])
    width = .00119*np.array([13,18,33,42,46,43,37,29,18,10,3,.2] if pale else
                           [15,26,50,53,49,43,34,25,18,11,3,.2])
    thick = .001*np.array([12,12,10,9,8,7,6,5,3.5,2.5,1.2,.12])
    backbone = grip + np.outer(1.511 + .508*q, axis)
    channels = np.array([0,.05,.6,1,1,1,1,.8,.35,0,0,0])
    for s in (-1,1):
        def column(u):
            t = abs(u)
            ridge = np.interp(t,[0,.09,.24,.48,.83,1],[1,.84,.72,.54,.27,.025])
            hollow = np.interp(t,[0,.09,.18,.30,.415,.48],[0,0,.18,.32,.12,0])
            return backbone + np.outer(width*u,edge) + np.outer(s*thick*(ridge-hollow*channels),face)
        lanes = [-1,-.83,-.48,-.415,-.30,-.18,-.09,-.05,0,.05,.09,.18,.30,.415,.48,.83,1]
        for a,b in zip(lanes,lanes[1:]):
            uv = np.stack(np.meshgrid([.5+.49*a*s,.5+.49*b*s],1-q),-1)
            tile = BRASS if pale and max(abs(a),abs(b)) <= .05 else BLADE
            mesh.panel(np.stack((column(a),column(b)),axis=1),s*face,tile,uv)
        p = column(s)
        mesh.panel(np.stack([p,p-np.outer(.05*s*thick,face)],axis=1),s*edge,BLADE)
    if not pale:
        # Hollow-ground lateral beak. Both faces taper into a sharpened rim.
        spine = np.array([[1.47,.012],[1.50,.039],[1.535,.076],[1.58,.107],
                          [1.637,.132],[1.70,.148],[1.74,.151]])
        chord = np.array([.023,.03,.027,.022,.015,.008,.0003])
        depth = np.array([.012,.01,.009,.006,.004,.002,.0001])
        p = grip + np.outer(spine[:,0],axis) - np.outer(spine[:,1],edge)
        tangent = unit(np.gradient(p,axis=0))
        across = unit(np.cross(tangent,face))
        for s in [-1,1]:
            for d in [-1,1]:
                mesh.panel(np.stack([p+s*across*chord[:,None],p+np.outer(depth*d,face)],axis=1),
                           d*face,BLADE)


def build(g, skin, name, view, faces):
    """Use the kit's actual armature lengths, with the spear lying along bind Z."""
    names = [g.j['nodes'][n]['name'] for n in skin['joints']]
    rest = np.linalg.inv(g.get(skin['inverseBindMatrices']).reshape(-1,4,4))[:,3,:3].astype(float)
    right, left = names.index('handR'), names.index('handL')
    elbow_l, elbow_r = names.index('armBL'), names.index('armBR')
    pale = name.startswith('wardens')
    basis = frame([0.,0.,1.], rest[right] - rest[elbow_r])
    grip = rest[right] + basis[:,0]*.092
    weapon = Weapon(right)
    spear(weapon, grip, basis, pale)
    weapon.joint = elbow_l
    shield(weapon, rest[elbow_l], rest[left], pale)
    arms = Weapon(right)
    arms.spear_data = names, rest, grip, basis
    for side, sign in [('L',1),('R',-1)]:
        arms.joint = names.index('armB'+side)
        elbow, wrist = rest[arms.joint], rest[names.index('hand'+side)]
        vambrace(arms, elbow, wrist, sign)
        arms.joint = names.index('armA'+side)
        upper_sleeve(arms,rest[arms.joint],elbow,names.index('hips'),sign)
        arms.joint = names.index('hand'+side)
        if side == 'L':
            along = unit(wrist-elbow)
            upright = unit(np.cross(along,np.cross([0.,0.,1.],along)))
            gauntlet(arms,wrist + .092*along,upright,wrist,True)
        else:
            gauntlet(arms,grip,basis[:,2],wrist,False)
    return data(arms),data(weapon),arms


def ramp(a,b,t):
    v = np.clip((t-a)/(b-a),0.,1.)
    return v*v*(3.-2.*v)


def animate(arms, matrices, clip, role):
    """Carry at a diagonal, draw back from the shoulder, thrust and recover.

    The right glove and spear share a rigid transform about the grip. The
    shield is strapped to the other forearm. Its handle and fist move together.
    """
    names, rest, grip, basis = arms.spear_data
    motion = matrices.copy()
    idx = names.index
    left, right = idx('handL'), idx('handR')
    el, er = idx('armBL'), idx('armBR')
    left_axis = unit(rest[left]-rest[el])
    left_out = unit(np.cross([0.,0.,1.],left_axis))
    left_bind = np.stack([left_axis,left_out,np.cross(left_axis,left_out)],-1)
    right_bind = frame(rest[right]-rest[er],[0.,0.,1.])
    L, R = np.linalg.norm(rest[left]-rest[el]),np.linalg.norm(rest[right]-rest[er])
    for m,t in zip(motion,np.linspace(0,1,len(motion))):
        def place(j, rot, origin, target):
            m[j,:,:3] = rot
            m[j,:,3] = target - rot @ origin

        wind = fire = block = hit = 0.
        if clip.startswith('Attack'):
            wind = ramp(.0,.24,t)*(1-ramp(.30,.49,t))
            fire = ramp(.28,.54,t)*(1-ramp(.61,.97,t))
        elif clip == 'Block':
            block = ramp(0,.35,t)*(1-ramp(.65,1,t))
        elif clip == 'Hit':
            hit = ramp(.0,.17,t)*(1-ramp(.23,1.,t))
        # Keep the original strides and lateral gait with a lighter camera-relative bob.
        stride = {'Run':1.,'Walk':.60}.get(clip,0.)
        wave = np.sin(TAU*t)
        pulse = (1.-np.cos(2.*TAU*t))*.5
        sway = np.array([.022*stride*wave, -.032*stride*pulse + .005*wave,
                         .023*stride*np.cos(TAU*t)])
        pose = np.array([-.285,1.324,.318]) + sway
        pose += np.array([-.048,.027,-.164])*wind
        pose += np.array([.166,.121,.41])*fire
        pose += np.array([-.057,-.031,.009])*block + np.array([-.046,-.098,-.07])*hit
        look = np.array([-.108,.536,.84]) + np.array([.042,-.064,.02])*stride*wave
        look += np.array([.119,-.29,.15])*wind + np.array([.168,-.486,.16])*fire
        look += np.array([-.07,.048,-.02])*block + np.array([-.135,-.07,-.09])*hit
        # Guide the socket toward the reticle. The shoulder drives the reach,
        # with the wrist still above and inside the bracer at full extension.
        hand = frame(look,np.array([.80,.61,0.]) + fire*np.array([.22,-.22,0.]))
        place(right,hand@basis.T,grip,pose)
        wrist = pose - .092*hand[:,0]
        direction = unit(np.array([.12,.34,.94]) + np.array([.07,-.24,.06])*fire)
        elbow = wrist - R*direction
        place(er,frame(direction,[0.,-1.,0.])@right_bind.T,rest[er],elbow)
        place(idx('armAR'),np.eye(3),rest[er],elbow)

        wrist = np.array([.228,1.242,.342]) - sway*.58
        guard_shift = .013 if role.startswith('wardens') else .114
        wrist += np.array([guard_shift,.133,.047])*block + np.array([.048,-.062,-.052])*fire
        wrist += np.array([.04,-.074,-.05])*hit
        across = unit(np.array([-.45,.05,.89]) + np.array([-.52,.02,-.59])*block)
        out = unit(np.cross([0.,1.,0.],across))
        rotation = np.stack([across,out,np.cross(across,out)],-1) @ left_bind.T
        for j in (left,el):
            place(j,rotation,rest[left],wrist)
        place(idx('armAL'),np.eye(3),rest[el],wrist - L*across)
    return motion
