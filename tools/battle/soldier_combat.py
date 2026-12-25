"""Bake opponent-facing guard, footwork and contact poses for the 17-joint infantry.

The strike, catch and deflection curves share normalized time. The event at
one half is sampled exactly, even when the battle varies the attack duration.
Coordinates use the art's metres, +Z ahead, +X towards the shield hand.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

X, Y, Z = np.eye(3)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.e-9)


def turn(x, y, z):
    """Yaw, pitch, roll in that order. Angles are radians."""
    a, b, c = np.broadcast_arrays(x, y, z)
    sx, sy, sz = np.sin((a, b, c))
    cx, cy, cz = np.cos((a, b, c))
    return np.stack((cy*cz+sy*sx*sz, -cy*sz+sy*sx*cz, sy*cx,
                     cx*sz, cx*cz, -sx,
                     -sy*cz+cy*sx*sz, sy*sz+cy*sx*cz, cy*cx), -1).reshape(a.shape+(3, 3))


def rotate(q, v):
    return (q @ np.asarray(v)[..., None])[..., 0]


def align(a, b):
    """Minimal twist alignment. Limb directions here never become antipodes."""
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    m = np.cross(np.eye(3), v[..., None, :])
    return np.eye(3)+m+(m @ m)/(1+(a*b).sum(-1)[..., None, None])


def frame(long, across):
    z = unit(long)
    y = unit(np.cross(z, across))
    return np.stack((np.cross(y, z), y, z), -1)


def ramp(t, a, b):
    q = np.clip((t-a)/(b-a), 0., 1.)
    return q*q*(3.-2.*q)


def curve(t, times, values):
    """Shape-preserving cubic for grip travel through successive key poses."""
    p = np.asarray(values)
    h = np.diff(times)[:, None]
    sec = np.diff(p, axis=0)/h
    d = np.zeros_like(p)
    a, b = sec[:-1], sec[1:]
    use = a*b > 0
    d[1:-1][use] = 2*a[use]*b[use]/(a+b)[use]
    j = np.clip(np.searchsorted(times, t)-1, 0, len(h)-1)
    u = ((t-np.asarray(times)[j])[:, None]/h[j])
    return (p[j]+(p[j+1]-p[j])*u*u*(3-2*u)
            +h[j]*u*(1-u)*((1-u)*d[j]-u*d[j+1]))


class Skeleton:
    def __init__(self, names, rest, frames):
        self.index = {name: i for i, name in enumerate(names)}
        self.rest = dict(zip(names, rest))
        self.pose = np.zeros((frames, len(names), 3, 4))
        self.length = lambda a, b: np.linalg.norm(self.rest[a]-self.rest[b])

    def put(self, name, at, q):
        m = self.pose[:, self.index[name]]
        m[:, :, :3] = q
        m[:, :, 3] = at-rotate(q, self.rest[name])

    def point(self, parent, child):
        m = self.pose[:, self.index[parent]]
        return rotate(m[:, :, :3], self.rest[child])+m[:, :, 3]

    def relax(self, chain, sigma, loop=False):
        """Round angular corners in time, rebuilding the chain at bind lengths."""
        for parent, name in zip(chain, chain[1:]):
            q = Rotation.from_matrix(self.pose[:,self.index[name],:,:3]).as_quat()
            # Unwrap the double cover before averaging adjacent orientations.
            q[1:] *= np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
            if loop:
                q[:-1] = gaussian_filter1d(q[:-1],sigma,axis=0,mode='wrap')
                q[-1] = q[0]
            else:
                eased = gaussian_filter1d(q,sigma,axis=0,mode='nearest')
                u = np.arange(len(q))
                q += (eased-q)*ramp(np.minimum(u,u[::-1]),0.,3.)[:,None]
            self.put(name,self.point(parent,name),Rotation.from_quat(q).as_matrix())

    def limb(self, a, b, c, root, goal, pole, rotation, preserve_twist=False):
        # Two-link solve in world space. Keep both original lengths even at
        # extreme reach. Leave a small bend to prevent a snapping elbow.
        d = goal-root
        r, s = self.length(a, b), self.length(b, c)
        # Ease into extension before the IK singularity. A boot bearing
        # weight needs much tighter tolerance than one in flight.
        length = np.linalg.norm(d,axis=1,keepdims=True)
        if preserve_twist:
            soft = .0005
        elif b.startswith('arm'):
            soft = .069
        else:
            soft = .004+.055*ramp(goal[:,1:2],.105,.209)
        limit = .998*(r+s)-soft
        reach = np.minimum(length,limit)-soft*np.expm1(-np.maximum(length-limit,0.)/soft)
        reach = np.maximum(reach,abs(r-s)+.006)
        n = unit(d)
        along = (r*r-s*s+reach*reach)/(2*reach)
        bend = unit(pole-n*(pole*n).sum(-1, keepdims=True))
        elbow = root+n*along+bend*np.sqrt(np.maximum(0., r*r-along*along))
        end = root+n*reach
        if preserve_twist:
            # Preserve the authored twist while correcting foot clearance
            # as a knee folds under the body during a recovery.
            old = self.point(a,b)
            qa = align(old-root,elbow-root) @ self.pose[:,self.index[a],:,:3]
            qb = align(self.point(b,c)-old,end-elbow) @ self.pose[:,self.index[b],:,:3]
            self.put(a,root,qa)
            self.put(b,elbow,qb)
            self.put(c,end,rotation)
            return
        self.put(a, root, align(self.rest[b]-self.rest[a], elbow-root))
        forearm = self.rest[c]-self.rest[b]
        if b.startswith('arm'):
            # The gauntlet can turn nearly opposite to bind in a high guard.
            # Orient via the forward guard hemisphere to avoid an axial flip.
            q = align(Z, end-elbow) @ align(forearm, Z)
        else:
            q = align(forearm, end-elbow)
        self.put(b, elbow, q)
        self.put(c, end, rotation)

    def grip(self, side, centre, axis, palm, pole, spear=False, bow=False):
        a, b, c = 'armA'+side, 'armB'+side, 'hand'+side
        diff = self.rest[c]-self.rest[b]
        long = Z if spear or bow else Z+.22*Y
        if spear:
            offset = frame(Z, diff)[:, 0]*.092
        else:
            # The source gear's grip sits at HA + 14 mm forward.
            off = rotate(turn(0, 0, .30), np.array([.022, -.08, .01]))
            offset = off*np.array([1 if side == 'L' else -1, 1, 1])+.014*Z
        q = frame(axis, palm) @ frame(long, diff).T
        wrist = centre-rotate(q, offset)
        self.limb(a, b, c, self.point('chest', a), wrist, pole, q)

    def guard(self, opening, raise_guard, catch, kick, high, slip, low=0., shove=0., hang=0.):
        # The board is strapped to the left forearm. Elbow position, forearm
        # rotation and fist all drive its original bind frame, without scaling.
        shoulder = self.point('chest', 'armAL')
        upper = self.rest['armBL']-self.rest['armAL']
        lower = self.rest['handL']-self.rest['armBL']
        direction = np.stack((.092+.125*opening-.122*raise_guard,
                              -.336+.267*raise_guard+.048*high-.047*slip,
                              .232-.062*opening+.061*raise_guard-.065*kick), -1)
        # Up to roof his head, down to cover the thigh, or straight out into the other man.
        direction = (direction+np.multiply.outer(high,[.02,.27,.10])
                     +np.multiply.outer(low,[.03,-.19,.05])+np.multiply.outer(shove,[-.10,.20,.27]))
        direction = direction+hang*np.array([.045,-.13,-.235])
        elbow = shoulder+unit(direction)*np.linalg.norm(upper)
        yaw = .55+.61*opening-.58*raise_guard+.13*kick+.23*slip
        q = turn(-.12-.16*kick+.1*catch-.52*high+.40*low-.08*shove, yaw-.20*shove, -.18*high+.15*opening+.14-.20*raise_guard)
        if hang:
            # Off his guard he lets the board hang by his side, its face turned outwards.
            q = turn(*HANG) @ q
        source = frame(np.cross(Z, lower), lower)
        forearm = q @ np.diag([-1., -1., 1.]) @ source.T
        self.put('armAL', shoulder, align(upper, direction))
        self.put('armBL', elbow, forearm)
        self.put('handL', elbow+rotate(forearm, lower), forearm)


    def draw_in(self, centre, axis):
        """Bring a sword held in both hands near enough for the left arm, whose fist is GRIP metres behind the right one."""
        # The pommel stays in front of his ribs, however he leans.
        chest = self.pose[:,self.index['chest'],:,:3]
        ribs = self.point('spine','chest')
        for back in (.19,0.):
            d = rotate(chest.transpose(0,2,1),centre-back*axis-ribs)
            near = np.exp(-(d[:,0]/.24)**4)*np.exp(-((d[:,1]+.02)/.36)**4)
            centre = centre+(near*np.logaddexp(0.,(.225-d[:,2])/.03)*.03)[:,None]*chest[:,:,2]
        root = self.point('chest','armAL')
        reach = self.length('armAL','armBL')+self.length('armBL','handL')-.02
        for _ in range(3):
            d = centre-GRIP*axis-root
            far = np.linalg.norm(d,axis=1,keepdims=True)
            centre = centre-d/far*np.logaddexp(0.,(far-reach)/.03)*.03
        return centre

    def second_hand(self, spear):
        """Close the left fist round the shaft that the right hand holds: behind it on a sword, ahead of it on a spear. Where the
        arm is too short to keep GAP metres between the hands, the fist slides back along the shaft."""
        hold, along = (SPEAR_HOLD, Z) if spear else (SWORD_HOLD, unit(Z+.22*Y))
        right = self.pose[:,self.index['handR']]
        centre = rotate(right[:,:,:3],hold)+right[:,:,3]
        axis = rotate(right[:,:,:3],along)
        root = self.point('chest','armAL')
        gap = np.full(len(axis),-GRIP)
        if spear:
            # Where the shaft leaves the sphere that he can reach.
            d, reach = centre-root, self.length('armAL','armBL')+self.length('armBL','handL')+.04
            b = (d*axis).sum(1)
            far = -b+np.sqrt(np.maximum(reach**2-(d*d).sum(1)+b*b,.01))
            gap = GAP-.07*np.logaddexp(0.,(GAP-far)/.07)
            gap = .15+.03*np.logaddexp(0.,(gap-.15)/.03)
        target = centre+gap[:,None]*axis
        chest = self.pose[:,self.index['chest'],:,:3]
        # The wrist gives: the fist follows the forearm, but keeps much of its place against the other fist.
        fore = unit(target-root-rotate(chest,[.13,-.24,.06]))
        fore = fore+(.4 if spear else 1.6)*rotate(right[:,:,:3],BESIDE[int(spear)])
        q = frame(axis,fore) @ frame(along,self.rest['handL']-self.rest['armBL']).T
        self.limb('armAL','armBL','handL',root,target-rotate(q,hold*[-1,1,1]-self.rest['handL']),rotate(chest,[.72,-1.,-.10]),q)

    def idle_hand(self, swing):
        """The left arm hangs by his side, and swings as he walks."""
        root = self.point('chest','armAL')
        lower = self.rest['handL']-self.rest['armBL']
        goal = root+np.stack((.115+0*swing,-.495+.03*swing**2,.055+.13*swing),-1)
        way = np.stack((-.02+0*swing,-1.+0*swing,.26+.25*swing),-1)
        self.limb('armAL','armBL','handL',root,goal,[.5,-.2,-1.],align(np.broadcast_to(lower,way.shape),way))


# Middle of the right fist round the shaft
BESIDE = np.array([[-.933,.317,-.171],[-.325,.800,.505]])    # where the left forearm points at rest, in the bind pose of the right hand
SWORD_HOLD, SPEAR_HOLD, GRIP, GAP = np.array([-.5357,.9431,.0463]), np.array([-.5400,.9360,.0150]), .125, .56
HANG = (.0,.85,-.95)
# How a man stands or strolls with nobody to fight: the weapon out of the way.
IDLE_SWORD = np.array([-.355,.94,-.05,-.87,-.40,0.])
IDLE_SPEAR = np.array([-.355,1.13,.21,1.50,.02,.25])


# Each point is grip centre (metres), elevation, traverse and wrist roll.
# Cut from the shoulder, sweep across the body, point thrust, low cut.
SWORD = (
    ((-.32,1.74,.08, 2.73,-.20,.01), (-.155,1.36,.73,-.11,.19,.27), (-.022,1.01,.55,-.74,.51,.65)),
    ((-.61,1.32,.02, .54,-1.32,.72), (-.17,1.27,.72,.09,.22,1.05), (.074,1.19,.63,-.10,1.12,1.19)),
    ((-.35,1.27,-.015, .07,.02,.48), (-.12,1.27,.85,.12,.14,.77), (-.116,1.28,.79,.16,.15,.82)),
    ((-.36,1.65,.075, 2.23,-.36,.38), (-.14,.88,.72,-.94,.18,.44), (-.08,.71,.48,-1.21,.36,.76)),
    # Rising cut, high backhand and a shoulder feint into a short stab.
    ((-.50,.97,.06,-.42,-.83,.30),(-.21,1.21,.67,.16,.24,.67),(-.11,1.58,.49,1.29,.39,.91)),
    ((-.16,1.60,.36,1.45,1.15,1.39),(-.13,1.46,.64,.02,.10,1.29),(-.58,1.15,.33,-.42,-.92,.92)),
    ((-.365,1.066,.094,.13,-.14,.73),(-.13,1.128,.79,-.07,.17,.88),(-.18,1.184,.635,.055,.08,.66)),
    # The shield does the work and the sword waits behind it, then a chop from
    # behind the head with all his weight, and a flat cut at the thigh.
    None,
    ((-.21,1.83,-.05,2.62,-.10,.04),(-.13,1.23,.78,-.17,.12,.16),(-.05,.85,.55,-1.02,.20,.30)),
    ((-.59,1.08,.03,.12,-1.30,1.18),(-.18,.99,.70,-.20,.12,1.32),(.05,1.02,.57,-.16,1.02,1.38)),
)
SPEAR = (
    ((-.34,1.49,-.02,.14,.08,.48), (-.26,1.46,.69,-.06,.14,.58), (-.26,1.39,.59,-.13,.19,.57)),
    ((-.41,1.06,.01,-.05,-.24,.87), (-.25,1.11,.67,.08,.14,.85), (-.18,1.19,.57,.095,.32,.89)),
    ((-.33,1.34,-.035,.05,.04,.77), (-.24,1.25,.79,-.04,.12,.74), (-.21,1.21,.71,-.06,.13,.74)),
    ((-.35,1.38,.02,.19,.15,.77), (-.25,.93,.55,-.41,.14,.62), (-.26,.84,.36,-.51,.13,.66)),
    ((-.42,.93,.02,-.21,-.18,.60),(-.26,1.08,.66,.052,.158,.66),(-.30,1.39,.36,.44,.21,.62)),
    ((-.42,1.68,.07,.44,.03,.16),(-.32,1.64,.625,-.23,.16,.21),(-.41,1.35,.401,-.36,.08,.34)),
    ((-.36,1.21,.013,.08,-.21,.71),(-.284,1.23,.77,.143,.135,.62),(-.32,1.25,.48,.214,.12,.58)),
    None,
    ((-.36,1.76,.02,-.04,.03,.20),(-.24,1.47,.72,-.31,.13,.24),(-.25,1.24,.52,-.47,.12,.30)),
    ((-.42,1.03,-.03,-.03,-.08,.76),(-.27,1.01,.76,-.20,.11,.72),(-.30,1.02,.47,-.17,.10,.70)),
)


def weapon_pose(t, spear, attack, move, checked, body, sway, brace, kick, slip, recoil, style=0, easy=False):
    start = np.array([-.306,1.16,.27,.41,.018,.68] if spear else [-.263,1.168,.30,1.22,.13,.17])
    if easy:
        p = np.tile(IDLE_SPEAR if spear else IDLE_SWORD, (len(t), 1))
        p[:, :3] += .8*(body-[0., .935, 0.])
        p[:, 3] += .03*sway
    elif attack and move == 7:
        # The weapon rides behind the shield, close to the hip.
        press = ramp(t,.25,.50)*(1-ramp(t,.60,.95))
        p = np.tile(start, (len(t), 1))
        p[:, :3] += body-[0., .935, 0.]+press[:,None]*np.array([-.07,-.03,-.20])
        p[:, 3] -= (.12 if spear else .22)*press
    elif attack:
        wind, strike, finish = map(np.array, (SPEAR if spear else SWORD)[move])
        if checked and move<4:
            # Catch at the shield face instead of swinging through it.
            strike = np.array([-.28,1.26,.152,.01,.155,.65] if spear else [-.265,1.29,.268,.01,.31,.40])
            strike[1] += (.086, -.083, 0.)[move]
            finish = strike+np.array([-.093,.087,-.052,.18 if spear else .70,-.17,.08])
        # Start the hand out of the windup first, then release the wrist.
        # Both tracks meet on the same contact sample.
        keys = [start,wind,strike,finish,start]
        p = curve(t, [0,.226,.50,.63,1.], keys)
        p[:,3:] = curve(t, [0,.255,.50,.674,1.], keys)[:,3:]
        if move>=4:
            # A caught blow shares the whole approach. Only the rebound
            # diverges, so switching clips on the hit frame stays continuous.
            times = [0,(.275,.32,.316,.27,.35,.30)[move-4],.50,.658,.85,1.]
            if checked:
                finish = strike+np.array([-.08,.065,-.24,.23 if spear else .73,-.29,-.1])
                times[3] = .618
            poses = [start,wind,strike,finish,.72*start+.28*finish,start]
            if move==6:
                times.insert(1,.162)
                poses.insert(1,[-.279,1.433,.369,.32 if spear else .73,.012,.44])
            p = curve(t,times,poses)
    else:
        p = np.tile(start, (len(t), 1))
        p[:, :3] += body-[0., .935, 0.]
        p[:, 0] -= .11*brace+.103*recoil
        p[:, 1] += .083*brace-.15*slip-.17*recoil+.027*sway
        p[:, 2] -= .14*brace+.087*kick+.16*recoil
        p[:, 3] += (.17 if spear else .34)*brace-.24*recoil+.067*sway
        p[:, 4] -= .13*recoil+.08*kick
        if style == 1:
            # The weapon stays low under a raised shield.
            p[:, :3] += brace[:,None]*np.array([-.03,-.13,-.02])
        elif style == 3:
            # He beats the blow aside with his own weapon, across his body and out again.
            across = np.array([.10,.10,.34,-.12,.42,.30] if spear else [.13,.21,.38,-.10,.62,.55])
            p += (brace*(1.-.4*kick))[:,None]*across+kick[:,None]*np.array([-.16,.03,.05,-.10,-.52,.10])
    elev, az, roll = p[:, 3:].T
    q = turn(-elev, az, roll)
    return p[:, :3], q[:, :, 2], -q[:, :, 1]



# The same moves for a man without a shield, with both hands on the shaft. Attack 8 puts it across the other man's chest and shoves.
SWORD_2H = (
    ((-.12,1.66,.15, 2.05,-.10,.05), (-.09,1.33,.62,-.05,.10,.12), (.02,.98,.48,-.80,.42,.40)),
    ((-.30,1.40,.10, .75,-1.05,.62), (-.09,1.25,.62,.09,.12,.95), (.13,1.18,.46,-.05,1.05,1.05)),
    ((-.22,1.12,.10, .10,.05,.40), (-.07,1.26,.70,.10,.08,.60), (-.07,1.24,.62,.14,.10,.62)),
    ((-.13,1.56,.20, 1.50,-.15,.16), (-.08,.94,.58,-.84,.14,.30), (-.03,.80,.44,-1.02,.30,.44)),
    ((-.30,.92,.16,-.50,-.70,.30),(-.10,1.18,.60,.16,.16,.60),(.02,1.52,.42,1.25,.40,.80)),
    ((.10,1.56,.22,1.30,1.00,1.20),(-.05,1.42,.58,.05,.06,1.20),(-.30,1.12,.32,-.35,-.85,.90)),
    ((-.17,1.30,.16,.32,-.05,.60),(-.07,1.14,.66,-.05,.08,.70),(-.10,1.18,.50,.10,.05,.60)),
    ((-.12,1.18,.22,1.25,.25,.20),(-.12,1.27,.56,1.15,.50,.40),(-.12,1.22,.42,1.20,.30,.30)),
    ((-.10,1.62,.22,1.60,-.05,.02),(-.07,1.20,.64,-.20,.08,.10),(-.01,.84,.46,-1.05,.12,.20)),
    ((-.31,1.05,.12,.15,-1.15,1.10),(-.10,.98,.60,-.20,.08,1.25),(.12,1.00,.44,-.14,.95,1.30)),
)
SPEAR_2H = (
    ((-.22,1.36,-.10,.06,.10,.50),(-.13,1.35,.46,-.05,.09,.55),(-.145,1.30,.34,-.10,.12,.55)),
    ((-.25,1.02,-.08,.00,-.10,.80),(-.13,1.08,.44,.08,.09,.82),(-.125,1.12,.34,.09,.20,.84)),
    ((-.27,1.18,-.07,.02,.04,.70),(-.165,1.20,.54,.01,.08,.70),(-.18,1.18,.44,-.02,.10,.70)),
    ((-.24,1.34,-.05,-.10,.10,.70),(-.145,1.02,.38,-.45,.12,.62),(-.20,.96,.20,-.50,.12,.64)),
    ((-.24,.92,-.05,-.18,-.05,.60),(-.10,1.05,.44,.06,.10,.64),(-.15,1.22,.24,.30,.16,.62)),
    ((-.26,1.50,-.04,.10,.06,.30),(-.20,1.48,.42,-.16,.10,.34),(-.24,1.28,.26,-.24,.10,.44)),
    ((-.27,1.10,-.01,.08,.06,.66),(-.21,1.18,.52,.10,.09,.64),(-.23,1.18,.30,.14,.10,.62)),
    ((-.26,1.02,.12,.75,.70,.50),(-.24,1.08,.44,.68,.92,.60),(-.25,1.04,.28,.70,.80,.55)),
    ((-.22,1.60,-.02,.16,.05,.24),(-.13,1.36,.46,-.27,.10,.30),(-.145,1.18,.32,-.38,.10,.40)),
    ((-.26,.98,-.10,-.06,-.04,.74),(-.105,.98,.50,-.16,.09,.72),(-.16,1.00,.28,-.12,.09,.72)),
)
READY_2H = np.array([-.12,1.03,.33,.98,.12,.12]), np.array([-.20,1.05,.02,.24,.17,.66])
# Before his face, over his head, down by his legs, and a beat across.
PARRY_2H = (np.array([[-.10,1.18,.40,1.30,.32,.30],[-.20,1.58,.28,.28,1.05,.50],[-.12,.98,.42,-.62,.45,.60],[.02,1.18,.44,.80,.62,.50]]),
            np.array([[-.22,1.12,.20,.86,.46,.55],[-.25,1.50,.20,.24,1.05,.45],[-.24,1.06,.16,-.42,.34,.60],[-.14,1.14,.20,.44,.50,.55]]))


def both_hands(t, spear, attack, move, checked, body, sway, brace, kick, slip, recoil, style):
    """What weapon_pose does, for a weapon held in both hands."""
    start = READY_2H[int(spear)]
    if attack:
        wind, strike, finish = map(np.array, (SPEAR_2H if spear else SWORD_2H)[move])
        rest = .55*start+.45*finish
        if checked:
            # The shafts meet and his own springs back.
            finish = strike+np.array([-.03,.05,-.17,.16 if spear else .55,-.12,.05])
            rest = .8*start+.2*finish
        times = [0,.27 if move < 4 else (.29,.31,.30,.24,.31,.30)[move-4],.50,.625 if checked else .655,.84,1.]
        keys = [start,wind,strike,finish,rest,start]
        p = curve(t,times,keys)
        times[1] += .025
        p[:,3:] = curve(t,times,keys)[:,3:]
    else:
        p = np.tile(start,(len(t),1))
        p[:,:3] += body-[0.,.935,0.]
        p[:,1] += .022*sway-.13*slip-.12*recoil
        p[:,2] -= .07*slip+.08*recoil
        p[:,3] += .05*sway-(.10 if spear else .55)*recoil
        if not spear:
            p[:,2] += .16*recoil
            p[:,4] += .30*recoil
        p += brace[:,None]*(PARRY_2H[int(spear)][style]-start)
        p[:,:3] += kick[:,None]*np.array([.02 if style == 3 else 0.,-.03 if style == 1 else 0.,.05 if style == 3 else -.06])
    elev, az, roll = p[:,3:].T
    q = turn(-elev,az,roll)
    return p[:,:3], q[:,:,2], -q[:,:,1]


def foot_cycle(phase, motion, travel, running, stride):
    """Constant ground velocity in stance, Hermite recovery with matching end velocities."""
    duty = .305 if running else .53 if travel else .52
    u = np.clip((phase-duty)/(1-duty), 0., 1.)
    # Ease the velocity reversal over the first and last part of swing.
    arc = u*u*(3.-2.*u)
    offset = stride*(duty*.5-phase+arc)
    lift = np.sin(np.pi*u)**2
    lift *= (.269 if running else .113 if travel else .086)*(1.+(.21 if running else .38)*np.sin(2*np.pi*u))
    if running:
        # Keep the heel clear until the shin starts sweeping back under
        # the body. Extending early locks the knee just before touchdown.
        lift += .055*ramp(u,.59,.86)*(1.-ramp(u,.86,1.))
    # Roll off the toe, then dorsiflex for heel strike. Rotate about the
    # contact patch to keep the sole above the ground through both pivots.
    heel = ramp(phase,duty*(.53 if running else .66),duty)*(1-ramp(u,.14,.57))
    toe = ramp(u,.56,.96)+1-ramp(phase,0.,duty*.23)
    pitch = motion[2]*((.67 if running else .41)*heel-.16*toe)
    lift += .095*(np.cos(pitch)-1)+np.where(pitch>0,.178,-.067)*np.sin(pitch)
    return offset[:,None]*motion+lift[:,None]*Y, pitch


def bake(name, seconds, kind, names, rest, two=False):
    # A man at rest moves slowly enough for a quarter of the rows.
    t = np.linspace(0., 1., 2*round(seconds*(8 if name.startswith('Rest') else 30))+1)
    actor = Skeleton(names, rest, len(t))
    checked = name.startswith('Bind')
    attack = checked or name.startswith('Attack')
    parry = name.startswith('Parry')
    number = int(name.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz') or 1)
    move = number-1 if attack else 0
    # Three ways to run: with the weapon at the guard, crouched behind the shield with it trailing, or upright with it in the air.
    gallop = number if name.startswith('Charge') else 0
    if gallop:
        name = 'Charge'
    # Against a common blow, one from above, one at the legs, or with the weapon.
    style = number-1 if parry else 0
    shoving = move == 7
    variant = move>=4
    heavy = name.startswith('Heavy')
    low = attack and move == 3
    bow, spear = kind == 'archer', kind == 'spearman'
    motion = {'March': Z, 'Back': -Z, 'StrafeL': X, 'StrafeR': -X, 'Travel': Z, 'Stroll': Z, 'Charge': Z}.get(name)
    travel, running = name in ('Travel','Stroll','Charge'), name == 'Charge'
    # Nobody to fight. 1 looks about him, 2 talks to the man on his left, 3 shifts his weight and stretches his neck.
    rest_pose = number if name.startswith('Rest') else 0
    easy = bool(rest_pose) or name == 'Stroll'
    swing = np.sin(2*np.pi*t)
    sway = swing if name == 'Ready' or motion is not None else 0*t
    wind = ramp(t,0,.224)*(1-ramp(t,.224,.49))*attack
    hit = ramp(t,.25,.505)*(1-ramp(t,.60,.97))*attack
    trail = ramp(t,.495,.656)*(1-ramp(t,.66,.95))*attack
    brace = ramp(t,.015,.39)*(1-ramp(t,.69,.987))*parry
    kick = ramp(t,.476,.575)*(1-ramp(t,.58,.78))*parry
    high, beneath, beat = (brace*(style==j) for j in (1,2,3))
    slip = ramp(t,.013,.386)*(1-ramp(t,.54,.989))*(name == 'Dodge')
    recoil = ramp(t,0,.274)*(1-ramp(t,.274,.97))*name.startswith('Stagger')
    if heavy:
        recoil = (ramp(t,0,.20)*(1-ramp(t,.22,.64))
                  +.32*ramp(t,.43,.62)*(1-ramp(t,.63,.96)))
    if variant:
        wind = ramp(t,0,.294)*(1-ramp(t,.302,.495))
        hit = ramp(t,.292,.50)*(1-ramp(t,.56,.90))
    back = recoil*{'B':1., 'F':-.82}.get(name[-1], 0.)
    side = recoil*{'L':1., 'R':-1.}.get(name[-1], 0.)
    hold = hit*(.23 if checked else 1.)
    opening = .22*wind+(.44 if checked else .86)*hit+.14*trail+.35*recoil
    # The rear leg pushes the hips ahead. The mass starts moving before
    # the sword, while the shoulders turn through the follow-through.
    drive = ramp(t,.155,.475)*(1-ramp(t,.57,.96))*attack
    shift = .017*sway-.037*wind-.027*hit+.035*brace-.097*slip+.083*side
    drop = .015*wind+.071*drive+.05*brace+.113*slip+.073*recoil+.086*low*hit
    forward = -.039*wind+(.024 if checked else .154)*drive+.027*brace-.053*kick-.085*slip-.072*back
    if variant:
        # The lead boot lands during acceleration and the hips settle
        # over it before recovery. A caught blow transfers mass back.
        k = move-4
        stop = ramp(t,.50,.602)*(1-ramp(t,.636,.858))*checked
        hold = hit-.63*stop
        opening = .37*wind+.87*hit+.17*trail-.27*stop
        shift = (-.052,.044,-.023,-.020,-.012,-.060)[k]*wind+(.019,-.041,-.048,.036,.010,.022)[k]*drive
        drop = (.115,.024,.068,.092,-.022,.085)[k]*wind+(.033,.072,.099,.060,.150,.145)[k]*drive+.026*stop
        forward = (-.075,-.038,-.059,-.092,-.080,-.050)[k]*wind+(.125,.112,.184,.255,.170,.130)[k]*drive-.106*stop
        if shoving:
            opening = 0*t
    if parry:
        # He gives at the knees under a blow from above and stoops to one at his legs.
        drop += .075*high+.150*beneath
        forward -= .040*high-.035*beneath
    if heavy:
        # Chest yields first. The knees absorb the blow as the boot
        # catches the body, with a counter-twist on the way up.
        plant = ramp(t,.088,.38)*(1-ramp(t,.46,.91))
        shift += side*.042
        drop += .125*plant+.021*recoil
        forward -= .043*back
    bob = .007*sway if motion is None else -.023-.014*np.cos(4*np.pi*(t-.037))
    if travel:
        shift = (.017 if running else .031)*np.sin(2*np.pi*(t-.035))
        bob = -.045-.041*np.cos(4*np.pi*(t-.12)) if running else -.037-.031*np.cos(4*np.pi*t)
    body = np.stack((shift, .935+bob-drop, forward), -1)
    twist = -.18+.037*sway-.25*wind+.75*hold+.09*trail-.24*brace-.44*slip+.32*recoil
    if bow:
        twist += .335*wind-.955*hold-.15*trail
    lean = .107+.017*sway-.107*wind+(.17+.32*low)*hold+.064*brace+.151*slip-.482*back
    cant = .012*sway+.061*wind-.089*hold+.076*brace+.39*slip-.346*side
    if variant:
        if not bow:
            twist = -.18+(-.41,.54,-.115,.26,-.20,-.50)[k]*wind+(.78,.65,.71,-.40,.56,.86)[k]*hold+(.13,-.48,.06,.05,.12,.22)[k]*trail
        lean = .107+(.16,-.157,.087,.10,-.24,.11)[k]*wind+(.025,.176,.211,.19,.40,.24)[k]*hold-.106*stop
        cant = (.184,-.13,.04,.03,.05,.12)[k]*wind+(-.122,.095,.13,-.03,-.05,.10)[k]*hold
    if parry:
        lean += -.150*high+.250*beneath+.03*beat
        twist += .62*beat-.30*beat*kick+.08*beneath
        cant += .05*beneath
    if heavy:
        twist += .29*side-.17*back-.36*plant
        lean += .39*plant
        cant -= .092*side
    if easy:
        twist, lean, cant = 0*t, .035+0*t, 0*t
        body[:,1] += .012
    glance, nod, tilt = 0*t, 0*t, 0*t
    if rest_pose:
        breath = np.sin(6*np.pi*t)
        settle = [np.sin(2*np.pi*t), .6*np.sin(2*np.pi*t)+.4*np.sin(4*np.pi*t), 1.5*np.sin(2*np.pi*t)][rest_pose-1]
        settle = settle*ramp(t,0,.08)*(1-ramp(t,.92,1.))
        away = lambda a,b,c,d: ramp(t,a,b)*(1-ramp(t,c,d))
        if rest_pose == 1:
            glance = .74*away(.08,.17,.36,.45)-.80*away(.50,.60,.80,.92)
            nod = -.09*away(.10,.20,.34,.44)
        elif rest_pose == 2:
            glance = .88*away(.05,.13,.72,.84)
            speak = away(.18,.24,.34,.38)+away(.50,.55,.66,.70)
            nod = .085*speak*np.sin(2*np.pi*13*t)+.10*away(.40,.43,.45,.48)
            tilt = .10*speak*np.sin(2*np.pi*3*t)
        else:
            glance = .30*away(.62,.70,.82,.92)
            nod = .34*away(.12,.22,.36,.46)-.20*away(.50,.57,.63,.72)
            tilt = .24*away(.50,.56,.60,.68)-.24*away(.60,.68,.72,.80)
        body[:,0] += .034*settle
        body[:,1] += .004*breath-.010*settle**2
        cant = -.050*settle
        twist = .20*glance+.05*settle
        lean = lean-.012*breath+.10*nod
    pelvis = .36*twist
    if name=='Ready':
        breath = np.sin(2*np.pi*t-.44)+np.sin(.44)
        lean -= .021*breath
        cant += .016*breath
        body[:,2] += .009*breath
    if motion is not None and not travel:
        counter = np.cos(2*np.pi*(t-.045))
        pelvis -= .083*motion[2]*counter
        twist += .103*motion[2]*counter+.054*motion[0]*sway
        cant -= .047*sway
    if travel:
        counter = np.cos(2*np.pi*(t-.045))
        pelvis = -.143*counter
        twist = (0. if easy else -.12)+(.26 if running else .156)*counter
        lean += .162 if running else .012
        cant = -.054*sway
        if gallop == 2:
            lean += .15+.02*np.cos(4*np.pi*t)
            twist = -.27+.17*counter
            body[:,1] -= .035
        elif gallop == 3:
            lean -= .10
            twist = .06+.36*counter
            cant = -.085*sway
            body[:,1] -= .012*np.cos(4*np.pi*(t-.12))
    if two and not easy:
        # His left shoulder leads, since both hands are on the shaft.
        twist = (-.50+.46*(twist+.18)) if spear else -.10+.86*(twist+.18)
    actor.put('hips', body, turn(.15*lean, pelvis, .17*cant))
    actor.put('spine', actor.point('hips','spine'), turn(.56*lean, .65*twist, .54*cant))
    actor.put('chest', actor.point('spine','chest'), turn(lean, twist, cant))
    actor.put('neck', actor.point('chest','neck'), turn(.46*lean+.4*nod, .48*twist+.45*glance, .57*cant+.4*tilt))
    actor.put('head', actor.point('neck','head'),
              turn(.071+nod+.052*hit+.531*low*hit+.15*slip-.27*back+.074*kick,
                   .068*sway+.17*recoil-.073*wind+glance, .28*cant+.14*kick+tilt))
    # Plant the rear foot while the lead boot lifts into the lunge. In the
    # movement cycles each stance foot slips back at the root's travel speed.
    for sign, suffix in [(1,'L'), (-1,'R')]:
        a, b, c = ('legA'+suffix, 'legB'+suffix, 'foot'+suffix)
        ankle = np.tile([.181*sign,.095,.172*sign-.01], (len(t),1))
        if rest_pose:
            ankle[:] = [.128*sign,.095,.035*sign-.01]
        pitch = 0*t
        if motion is not None:
            phase = (t+(.5 if sign < 0 else 0.)) % 1.
            if travel:
                ankle[:] = [(.096 if easy else .119)*sign,.095,-.071 if running else -.018]
            else:
                ankle[:,2] = .092*sign
            stride = (2.73 if running else 1.5225) if travel else (.68 if motion[2] else .52)
            delta,pitch = foot_cycle(phase,motion,travel,running,stride)
            if gallop > 1:
                # Heels kicked up behind him, or feet that hardly leave the grass.
                clear = np.maximum(delta[:,1]-(.095*(np.cos(pitch)-1)+np.where(pitch>0,.178,-.067)*np.sin(pitch)),0.)
                delta[:,1] += clear*(-.22 if gallop==2 else .24)
            ankle += delta
        elif heavy:
            # Catch step in the direction of lost balance.
            xdir = {'L':1.,'R':-1.}.get(name[-1],0.)
            zdir = {'B':-1.,'F':1.}.get(name[-1],0.)
            if (xdir+zdir)*sign>0:
                catch = ramp(t,.045,.347)*(1-ramp(t,.666,.942))
                ankle += catch[:,None]*(xdir*.176*X+zdir*.159*Z)
                ankle[:,1] += .26*catch*(1-catch)
        elif sign > 0:
            extend = ramp(t,.185,.397)*(1-ramp(t,.732,.924))*attack
            if variant:
                extend = ramp(t,.129,.405)*(1-ramp(t,.712,.962))
                ankle[:,0] += (.046,.085,-.017,-.02,.01,.06)[k]*extend
                ankle[:,2] += (.133,.092,.222,.262,.205,.165)[k]*extend
            else:
                ankle[:,2] += .203*extend
            ankle[:,1] += .088*extend*(1-extend)*4
            pitch = -.115*extend*(1-extend)*4
            # The trailing boot follows the push, then takes the weight
            # before the other foot recovers.
            follow = ramp(t,.29,.54)*(1-ramp(t,.54,.78))*(name=='Dodge')
            ankle[:,0] -= .096*follow
            ankle[:,1] += .068*follow*(1-follow)*4
        else:
            step = ramp(t,.0,.29)*(1-ramp(t,.78,1.))*(name=='Dodge')
            ankle[:,0] -= .147*step
            ankle[:,2] -= .095*step+.107*back
            ankle[:,1] += .041*hold+.026*recoil+.26*step*(1-step)
            pitch = .232*hold
        actor.limb(a,b,c,actor.point('hips',a), ankle, [(.07 if easy else .19)*sign,0.,1.],turn(pitch, (.08 if travel else .15 if easy else .205)*sign,0.))
    if bow:
        # A cornered archer rolls the stave forward from the wrist. The
        # upper horn catches high, sweeps from outside or checks the ribs.
        # Ranged Loose events retain the separate bow draw clip.
        rush = hold if variant else hit*(.20 if checked else 1.)
        across = (.24,.12,.27,.26,.18,.315,.205,.10,.22,.16)[move]
        lift = (.47,.34,.16,.01,.29,.48,.24,.30,.52,.05)[move]
        reach = (.71,.72,.676,.59,.67,.66,.75,.70,.70,.66)[move]
        hand = body+np.stack((.274+.096*wind+(across-.274)*hit+.08*trail,
                              .31+.048*sway+.056*wind+(lift-.31)*hit-.12*recoil,
                              .327-.115*wind+(reach-.327)*rush-.104*recoil), -1)
        # He has only the stave to turn a blow with: across his face, over his head, down by his thigh, or swept outwards.
        hand += np.multiply.outer(brace,((-.09,.10,.07),(-.12,.27,.02),(-.05,-.10,.12),(-.20,.09,.13))[style])
        if easy:
            hand += [.045,-.20,-.17]
        if gallop == 2:
            hand += [.075,-.17,-.30]
        elif gallop == 3:
            hand += [.10,.13,-.05]
        if heavy:
            # Keep the bow beyond the chest as the bowman doubles over.
            hand[:,2] += .165*plant+.073*recoil
        pitch = .17+((1.53,1.59,1.65,2.57,1.24,1.86,1.65,.62,1.80,1.95)[move]-.17)*hit-.29*wind+.08*trail
        roll = .254+(.23,-.74,.69,.28,-.44,.68,.47,.10,.15,-.55)[move]*wind-.29*hit
        az = (-.44,-.25,-.45,-.44,-.14,-.66,-.33,-.20,-.30,-.50)[move]*hit+.32*wind-.24*trail
        roll = roll+(.55,1.02,.30,-.25)[style]*brace
        q = turn(pitch,az,roll)
        actor.grip('L', hand, q[:,:,1], q[:,:,2], [.53,-1.,-.28], bow=True)
        goal = body+np.stack((-.215-.084*wind,.179+.111*hit+.042*sway,.28+.13*hit),-1)
        actor.limb('armAR','armBR','handR', actor.point('chest','armAR'),goal,
                   [-.91,-.85,-.43],turn(-1.09,-.13,.57))
    else:
        if not two:
            actor.guard(opening+.30*beat+.55*(gallop==3),brace*(.35 if style==3 else 1.)+.62*(gallop==2),hit,kick,high,slip,beneath,(hit-.45*wind)*shoving,float(easy))
        if two and not easy:
            centre, axis, palm = both_hands(t,spear,attack,move,checked,body,sway,brace,kick,slip,recoil,style)
        else:
            centre, axis, palm = weapon_pose(t,spear,attack,move,checked,body,sway,brace,kick,slip,recoil,style,easy)
        if gallop > 1:
            aloft = gallop == 3
            if two:
                centre = centre+([-.02,.16 if spear else .36,.02] if aloft else [-.06,-.10,-.06])
            else:
                centre = centre+([-.10,.20 if spear else .43,-.16] if aloft else [-.10,-.22,-.26])
            tilt = turn(*((-.30,.0,.10) if spear else (-.55,.10,.16)) if aloft else ((.16,-.10,0.) if spear else (1.05,-.25,.10)))
            axis, palm = rotate(tilt,axis), rotate(tilt,palm)
        if two and not easy and not spear:
            centre = actor.draw_in(centre,axis)
        actor.grip('R',centre,axis,palm,[-1.,-.65,-.36],spear=spear)
    for side,sign in [('L',1),('R',-1)][int(two):]:
        if motion is not None:
            # Propagate the stride from the shoulder to the wrist, with
            # less amplitude on the shield side and a reverse swing backing up.
            shoulder = actor.point('chest','armA'+side)
            amount = sign*(.41 if running else .245 if travel else .128)*(.45 if side=='L' else .3 if two and not easy else 1.)
            for part,lag,gain in [('armA',.062,1.),('armB',.093,.63),('hand',.119,.43)]:
                bone = part+side
                pivot = shoulder if part=='armA' else actor.point(('armA' if part=='armB' else 'armB')+side,bone)
                angle = amount*gain*np.cos(2*np.pi*(t-lag))
                actor.put(bone,pivot,turn(angle*motion[2],0,angle*motion[0]) @ actor.pose[:,actor.index[bone],:,:3])
        actor.relax(('chest','armA'+side,'armB'+side,'hand'+side),1.73,loop=motion is not None)
    if two and easy:
        actor.idle_hand(np.cos(2*np.pi*(t-.13)) if motion is not None else 0*t)
    elif two:
        actor.second_hand(spear)
    transforms = actor.pose.astype('<f4')
    assert np.isfinite(transforms).all()
    assert np.allclose(np.linalg.det(transforms[..., :3]), 1., atol=1.e-4)
    # A discontinuity in a limb pole can spin a cuff by a half turn between
    # rows and collapse the mesh when the GPU interpolates the matrices.
    rot = transforms[..., :3]
    trace = np.sum(rot[:-1]*rot[1:], axis=(-1,-2))
    assert np.all(trace > 1.+2.*np.cos(np.deg2rad(45.))), name
    assert np.allclose(transforms[0],transforms[-1],atol=1.e-6), name
    return seconds, transforms


def collapse(direction, names, rest, ready, rising=False, knocked=False, manner=1):
    """Articulate in the plane of the blow. A recovery leads with the
    chin and knees, while the hips lead the initial loss of balance.
    In the second manner his knees go first and he topples from them. In the
    third the blow spins him round as he falls."""
    t = np.linspace(0.,1.,65)
    actor = Skeleton(names,rest,len(t))
    side = {'L':1.,'R':-1.}.get(direction,0.)
    forward = 1. if direction=='F' else -1.
    contact = .78 if knocked else (.55,.69,.60)[manner-1]
    if rising:
        tilt = 1-ramp(t,.105,.88)
        curl = ramp(t,.015,.39)*(1-ramp(t,.59,1.))
        fold = ramp(t,.03,.30)*(1-ramp(t,.61,.98))
        weight = 1-ramp(t,.45,1.)
        impact = 0*t
    else:
        tilt = ramp(t,.04,contact)
        curl = ramp(t,0.,.24)*(1-ramp(t,.3,contact+.10))
        fold = ramp(t,.02,.29)*(1-ramp(t,contact-.07,contact+.18))
        weight = ramp(t,0.,contact-.07)
        if manner == 2:
            tilt = ramp(t,.29,contact)
            fold = ramp(t,.0,.33)*(1-ramp(t,contact-.05,contact+.20))
            weight = ramp(t,0.,.32)
            curl = .75*ramp(t,.03,.30)*(1-ramp(t,contact-.12,contact+.12))
        impact = ramp(t,contact,contact+.073)*(1-ramp(t,contact+.073,contact+.21))
    def fall(angle):
        return turn(forward*angle,0.,0.)
    lean = 1.524*tilt-.095*impact
    start = ready[0,:,:,:3].astype(float)
    # Blend from the exact guard by lifting the relative rotation along
    # the short arc. Build translations down the tree, never across it.
    def lay(name, parent, orient):
        ref = start[actor.index[name]]
        rot = Rotation.from_matrix(orient @ ref.T).as_rotvec()
        q = Rotation.from_rotvec(weight[:,None]*rot).as_matrix() @ ref
        actor.put(name,actor.point(parent,name),q)
    pelvis = np.column_stack((0.*tilt,.935-.78*tilt-.20*fold,.31*forward*tilt))
    actor.put('hips',pelvis,fall(lean) @ turn(.01605*(1-weight)+.05*curl,-.0648*(1-weight)+.13*tilt,0))
    # Tuck the chin, then roll the shoulders over the supporting leg
    # before extending the knees on the way up from a backward fall.
    tuck = .61*curl if rising and forward<0 else 0.
    torso = fall(lean) @ turn(.31*curl+tuck, .12*tilt,0.)
    lay('spine','hips',fall(lean) @ turn(.18*curl+.47*tuck,0,0))
    lay('chest','spine',torso)
    lay('neck','chest',fall(lean) @ turn(.43*curl+tuck,0,0))
    lay('head','neck',fall(lean) @ turn(.53*curl+tuck+.13*impact,.52*tilt,.07*side*tilt))
    for sign,suffix in [(1,'L'),(-1,'R')]:
        a,b,c = ('legA'+suffix,'legB'+suffix,'foot'+suffix)
        # The legs buckle unequally. The upper knee stays drawn up on
        # the ground while the other leg extends.
        flex = (1.55+.25*sign)*fold + (.33+.16*sign)*tilt
        if forward>0: flex *= 1.-.82*tilt
        thigh = fall(lean) @ turn(-(.62+.09*sign)*flex,sign*.12,.098*sign)
        if manner == 2:
            # Sink onto both knees, one after the other, with the shins behind.
            kneel = ramp(t,.03 if sign*(side or 1.)>0 else 0.,.33)*(1-ramp(t,contact-.10,contact+.17))
            flex = 1.62*kneel+(.30+.16*sign)*tilt*(1.-kneel)*(1. if forward<0 else .3)
            thigh = fall(lean) @ turn(-.09*kneel-.55*flex*(1.-kneel),sign*.13,.10*sign)
        shin = thigh @ turn(flex,0,0)
        lay(a,'hips',thigh)
        lay(b,a,shin)
        lay(c,b,shin @ turn(-.28*flex+.25*tilt,sign*.16,0))
        a,b,c = ('armA'+suffix,'armB'+suffix,'hand'+suffix)
        spread = .47+.26*sign+.48*curl
        upper = torso @ turn(-.67*curl-.16*tilt,sign*.21,sign*spread-.61*sign)
        fore = upper @ turn(-.79*curl-.23*tilt,sign*.17,.19*sign)
        lay(a,'chest',upper)
        lay(b,a,fore)
        # Let go of the ready angle. A dropped haft lies along the ground.
        lay(c,b,turn(.04*tilt,-1.03*sign*tilt,.12*sign*impact))
    if side:
        # A lateral hit spins the hips away before landing on the back.
        # Turning about a world-up axis leaves every support height intact.
        actor.pose[:] = turn(0.,-side*1.45*ramp(t,.015,contact+.07),0.)[:,None] @ actor.pose
    if manner == 3:
        way = side or (1. if forward>0 else -1.)
        actor.pose[:] = turn(0.,way*1.85*ramp(t,.0,contact+.05),0.)[:,None] @ actor.pose
    # Project the lowest anatomical contact onto the floor. This also
    # keeps the same resting pose for the knockdown and the start of rise.
    supports = [pelvis[:,1]-.145]
    for name,p in zip(names,rest):
        mat = actor.pose[:,actor.index[name]]
        if name.startswith('foot'):
            for z in [-.067,.178]:
                supports.append((mat @ np.r_[p+[0,-.095,z],1.])[:,1])
        else:
            radius = .137 if name in ('head','chest') else .084
            supports.append((mat @ np.r_[p,1.])[:,1]-radius)
    # Ease through successive changes of support (heel, knee, seat,
    # shoulder) without imparting a velocity discontinuity to the pelvis.
    height = pelvis[:,1]-np.min(supports,axis=0)
    smooth = gaussian_filter1d(height,2.8 if manner==2 else 2.,mode='nearest')
    # Anticipate local peaks rather than clipping to the floor a second
    # time, which would reintroduce a corner where the support changes.
    smooth += 1.22*gaussian_filter1d(np.maximum(height-smooth,0.),1.2,mode='nearest')
    height += (smooth-height)*ramp(t,0.,.08)*(1.-ramp(t,.92,1.))
    actor.pose[:,:,1,3] += (height-pelvis[:,1])[:,None]
    if rising:
        # Draw one foot under the body at a time. Blend rotations, never
        # translations, so the knees can fold without changing bone length.
        for sign,suffix in [(1,'L'),(-1,'R')]:
            a,b,c = ('legA'+suffix,'legB'+suffix,'foot'+suffix)
            plant = np.tile([.181*sign,.095,.172*sign-.01],(len(t),1))
            original = actor.point(b,c)
            free = actor.pose[:,[actor.index[j] for j in (a,b,c)],:,:3].copy()
            actor.limb(a,b,c,actor.point('hips',a),plant,[.19*sign,0.,1.],turn(0,.205*sign,0))
            start_step = (.23 if forward>0 else .055)+(.115 if sign<0 else 0.)
            step = ramp(t,start_step,start_step+.285)
            for k,(parent,bone) in enumerate(zip(('hips',a,b),(a,b,c))):
                source = free[:,k]
                target = actor.pose[:,actor.index[bone],:,:3]
                delta = Rotation.from_matrix(target @ source.transpose(0,2,1)).as_rotvec()
                q = Rotation.from_rotvec(step[:,None]*delta).as_matrix() @ source
                actor.put(bone,actor.point(parent,bone),q)
            ankle = actor.point(b,c)
            # Keep the heel and toe clear as the leg swings through.
            foot = actor.pose[:,actor.index[c],:,:3]
            sole = foot[:,1,1]*.095-np.minimum(-.067*foot[:,1,2],.178*foot[:,1,2])
            clearance = original[:,1]-.095*free[:,2,1,1]+np.minimum(-.067*free[:,2,1,2],.178*free[:,2,1,2])
            ankle[:,1] = sole+np.maximum(clearance,0.)*(1-step)+.11*step*(1-step)
            root = actor.point('hips',a)
            actor.limb(a,b,c,root,ankle,actor.point(a,b)-root,foot,preserve_twist=True)
    assert np.isfinite(actor.pose).all()
    r = actor.pose[:,:,:,:3]
    assert np.min((r[1:]*r[:-1]).sum((2,3)))>1.+2.*np.cos(np.deg2rad(30.))
    return 1.05,actor.pose.astype('<f4')


def shoot(names, rest, clip):
    """Draw and loose a bow, on the clock of the old clip: full draw at .59-.62 and the string free at .665.

    He nocks low with the chest half open and the bow arm bent, then raises the bow and pushes and pulls at once while the chest
    turns side-on. The old clip turned the chest first, which took the drawing arm straight through it. The legs are the old ones."""
    n = len(clip)
    t = np.linspace(0.,1.,n)
    actor = Skeleton(names,rest,n)
    actor.pose[:] = np.asarray(clip,dtype=float)
    index = actor.index
    old = actor.pose.copy()
    def point(joint, p):
        m = old[:,index[joint]]
        return rotate(m[:,:,:3],p)+m[:,:,3]
    heading = np.unwrap(np.arctan2(old[:,index['chest'],0,2],old[:,index['chest'],2,2]))
    full = np.abs(heading).max()
    open_, back = .40*ramp(t,.01,.19)+.60*ramp(t,.27,.53), ramp(t,.70,.97)
    side = open_*(1-back)
    old_side = np.abs(heading)/full
    # Turn waist, chest and shoulders together, and leave his face where he looks.
    spine = [names[1],names[2]]
    for parent,name,gain in ((names[0],spine[0],.66),(spine[0],spine[1],1.)):
        extra = -full*gain*(side-old_side)
        at = actor.point(parent,name)
        actor.put(name,at,turn(0*t,extra,0*t) @ old[:,index[name],:,:3])
    for parent,name in ((spine[1],names[3]),(names[3],names[4])):
        actor.put(name,actor.point(parent,name),old[:,index[name],:,:3])

    palm = {s:actor.rest['hand'+s]+np.array([.05 if s=='L' else -.05,-.05,.01]) for s in 'LR'}
    hold = round(.60*(n-1))
    def blend(a, b, w):
        q = Rotation.from_matrix(a.T @ b).as_rotvec()
        return a @ Rotation.from_rotvec(np.multiply.outer(w,q)).as_matrix()
    # The bow arm: raised in front of the belt with a bent elbow, then pushed out. Its old extended pose is the full draw.
    left, right = index['handL'], index['handR']
    far, home = point('handL',palm['L'])[hold], point('handL',palm['L'])[0]
    aim = old[hold,left,:,:3]
    # The old shaft pointed thirteen degrees past what he looked at. Bring bow and string onto one line straight ahead.
    nock = point('handR',palm['R'])[hold]+[.010,-.020,.010]
    aim = align((far+aim[:,2]*.052-nock)[None],Z[None])[0] @ aim
    far = np.array([nock[0],nock[1],far[2]+.005])-aim[:,2]*[.052,.052,0]
    bow = curve(t,[0,.09,.18,.24,.52,.70,.84,1],
                [home,[.33,1.10,.42],[.15,1.235,.535],[.135,1.265,.555],far,far,[.31,1.20,.55],home])
    turned = blend(old[0,left,:,:3],aim,ramp(t,.0,.17)*(1-ramp(t,.71,.96)))
    # The string at rest lies .143 m behind the grip. The drawing hand comes to it round the outside of the ribs.
    string = bow+rotate(turned,np.array([0,.143,0.]))
    anchor = point('handR',palm['R'])
    first = anchor[0]
    way = curve(t,[0,.05,.11,.165,1],[first,[-.31,.98,.24],[-.13,1.16,.42],string[round(.165*(n-1))],first])
    draw = ramp(t,.215,.545)
    pulled = string+(anchor[hold]-string)*draw[:,None]
    # After the shot the hand springs back past the jaw and comes down outside the shoulder.
    after = curve(t,[0,.63,.675,.77,.88,1],[anchor[hold],anchor[hold],[-.13,1.545,-.03],[-.37,1.33,.06],[-.38,1.02,.12],first])
    goal = np.where((t<.165)[:,None],way,np.where((t<.63)[:,None],pulled,after))
    goal = gaussian_filter1d(goal,1.,axis=0,mode='nearest')*(np.minimum(ramp(t,0,.05),ramp(1-t,0,.05)))[:,None]+goal*(1-np.minimum(ramp(t,0,.05),ramp(1-t,0,.05)))[:,None]
    pull = blend(old[0,right,:,:3],old[hold,right,:,:3],ramp(t,.03,.165)*(1-ramp(t,.655,.90)))
    for s,where,q,pole in (('L',bow,turned,[.75,-.75,-.25]),('R',goal,pull,None)):
        a,b,c = 'armA'+s,'armB'+s,'hand'+s
        root = actor.point('chest',a)
        if pole is None:
            # Elbow low and outside while he nocks, high and behind at the anchor.
            up = ramp(t,.24,.50)*(1-ramp(t,.66,.86))
            pole = np.outer(1-up,[-.85,-.75,.10])+np.outer(up,point(b,actor.rest[b])[hold]-point(a,actor.rest[a])[hold])
        else:
            pole = np.tile(pole,(n,1))
        # Ends exactly where the old clip begins and ends.
        edge = np.minimum(ramp(t,0,.12),ramp(1-t,0,.12))[:,None]
        pole = pole*edge+(point(b,actor.rest[b])-point(a,actor.rest[a]))*(1-edge)
        actor.limb(a,b,c,root,where-rotate(q,palm[s]-actor.rest[c]),pole,q)
        # The forearms keep the twist of the old clip at both ends; fold in over the first and last frames.
        for bone,parent in ((a,'chest'),(b,a),(c,b)):
            was,now = old[:,index[bone],:,:3],actor.pose[:,index[bone],:,:3].copy()
            q0 = Rotation.from_matrix(was.transpose(0,2,1) @ now).as_rotvec()
            actor.put(bone,actor.point(parent,bone),was @ Rotation.from_rotvec(q0*edge).as_matrix())
        actor.relax(('chest',a,b,c),1.9)
    # The old boots sink up to 15 mm into the ground as he sets his feet. Stand them on it.
    for s in 'LR':
        a,b,c = 'legA'+s,'legB'+s,'foot'+s
        ankle, foot = actor.point(b,c), actor.pose[:,index[c],:,:3].copy()
        sole = ankle[:,1]-.095*foot[:,1,1]+np.minimum(-.067*foot[:,1,2],.178*foot[:,1,2])
        root = actor.point('hips',a)
        actor.limb(a,b,c,root,ankle+np.outer(np.maximum(0.,-sole),Y),actor.point(a,b)-root,foot,preserve_twist=True)
    assert np.isfinite(actor.pose).all()
    return actor.pose.astype('<f4')


def expand(kind, names, rest, clips):
    """Return companion NPC clips. Leave the camera weapon banks unmodified."""
    lengths = {'Ready':2.8,'Travel':1.05,'Charge':.70,'March':1.05,'Back':1.05,'StrafeL':1.05,'StrafeR':1.05,
               'Dodge':.60,'Stroll':1.05,'Rest1':9.,'Rest2':9.,'Rest3':9.}
    lengths.update({'Charge2':.70,'Charge3':.70})
    lengths.update({'Parry'+n:.75 for n in '1234'})
    lengths.update({'Stagger'+side:.60 for side in 'BFLR'})
    lengths.update({'Attack'+n:.75 for n in '1234'})
    lengths.update({'Bind'+n:.75 for n in '123'})
    lengths.update({'Heavy'+side:.79 for side in 'BFLR'})
    for n,duration in zip(('5','6','7','8','9','10'),(.78,.88,.92,.74,1.02,.86)):
        lengths['Attack'+n] = lengths['Bind'+n] = duration
    extra = {name:bake(name,duration,kind,names,np.asarray(rest,dtype=float))
             for name,duration in lengths.items() if name not in clips}
    ready = (extra.get('Ready') or clips['Ready'])[1]
    for prefix,directions in [('Death','BFLR'),('Down','BF'),('Rise','BF')]:
        for side in directions:
            if prefix+side not in clips:
                extra[prefix+side] = collapse(side,names,rest,ready,prefix=='Rise',prefix=='Down')
    for manner in (2,3):
        for side in 'BFLR':
            extra[f'Death{side}{manner}'] = collapse(side,names,rest,ready,manner=manner)
    if kind!='archer':
        # Some men have no shield. They fall like the others, but stand, walk and fight with both hands on the shaft.
        extra.update({name+'_2h':bake(name,duration,kind,names,np.asarray(rest,dtype=float),two=True) for name,duration in lengths.items()})
    if kind=='archer':
        extra['Shoot'] = (clips['Attack'][0],shoot(names,rest,clips['Attack'][1]))
    return extra

