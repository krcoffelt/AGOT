"""Bake local finger articulation on top of the existing first-person hand transforms.

Mesh indices 0..31 belong to the soldier and first-person bow kit. The two hands
each reserve 15 indices (three phalanges per digit), regardless of build order.
World-space skinning matrices already incorporate the parent hand's inverse bind,
so each child rotates about a pivot expressed in mesh bind space.
"""
from dataclasses import dataclass

import numpy as np

FIRST = 32
LIMIT = FIRST + 30


@dataclass
class Finger:
    hand: int
    left: bool
    digit: int          # Little, ring, middle, index, thumb
    pivots: np.ndarray
    bend: np.ndarray
    spread: np.ndarray
    string: bool
    origin: np.ndarray
    axis: np.ndarray

    @property
    def first(self):
        return FIRST + (0 if self.left else 15) + 3 * self.digit

    def skin(self, panel, hinges):
        """Smooth leather through each hinge. Plates and pins use rigid segment weights."""
        count = len(panel) // 17
        assert count * 17 == len(panel)
        rings = panel.reshape(count, 17, 17)
        joints = [self.hand, self.first, self.first + 1, self.first + 2]
        for k, ring in enumerate(rings):
            # Adjacent rings blend into each other at the pivot, never across a whole finger.
            i = int(np.clip(np.searchsorted(hinges, k), 0, 2))
            if i and k - hinges[i-1] <= 1:
                i -= 1
            blend = np.clip(.5 + (k - hinges[i]) * .4, 0., 1.)
            ring[:, 8:10] = joints[i:i+2]
            ring[:, 12:14] = (1. - blend, blend)
        # Retain the actual skinned leather pad surface, including sidewalls.
        # Exclude the seam duplicates and immobile glove root.
        pads = rings[2:,:16].reshape(-1,17)
        self.samples = np.zeros((len(pads),4,4))
        for j, bone in enumerate(joints):
            weights = np.sum((pads[:,8:10] == bone)*pads[:,12:14], axis=1)
            self.samples[:,j,:3] = (pads[:,:3]-self.origin)*weights[:,None]
            self.samples[:,j,3] = weights
        self.samples = self.samples.reshape(len(pads),16)


def ease(t, start, end):
    s = np.clip((t - start) / (end - start), 0., 1.)
    return s*s*(3. - 2.*s)


def motion(finger, u, clip, role):
    """Return degrees of release relative to the sculpted closed-hand pose."""
    k = finger.digit
    offset = .73*k + (.48 if finger.left else 0.)
    short = k == 0
    thumb = k == 4
    # A little more give at the heel of the hand than at the index finger.
    tension = np.array([1.15, .88, .7, .82, .64])[k]
    squeezed = np.zeros_like(u)
    release = np.zeros_like(u)
    if clip == 'Pull':
        squeezed = ease(u,.02+.052*k,.76+.055*k)
        flex = .28 + 6.5*(1.-squeezed)
    elif clip in ('Idle', 'Ready'):
        # Breathing, plus a brief sequential readjustment of the grip.
        phase = u * (2.*np.pi)
        flex = 1.5 + .85*np.sin(phase+offset)
        flex += (1.6 if thumb else 3.2) * np.maximum(0., np.sin(phase-offset*.24))**9
    elif clip in ('Walk', 'Run'):
        step = 4.*np.pi*u + offset*.53
        flex = (1.3 + np.cos(step) + .18*np.sin(2.*step)) * (.78 if clip=='Run' else 1.25)
    elif clip.startswith('Attack'):
        if role.endswith('_archer'):
            # Close on the nock, anchor, then let the string roll off the pads.
            # First-person input holds at .62, so all opening follows that row.
            squeezed = ease(u,.13,.36)*(1.-ease(u,.62,.72))
            delay = [.021,.009,.004,.0,.012][k]
            release = ease(u,.625+delay,.674+delay)*(1.-.88*ease(u,.75,.96))
        else:
            # Tighten a little ahead of contact. Spear thrusts hold pressure longer.
            delay = k*.011
            peak = .74 if role.endswith('_spearman') else .57
            squeezed = ease(u,.07+delay,.3+delay)*(1.-ease(u,peak,.91))
            release = .065*ease(u,peak,peak+.09)*(1.-ease(u,peak+.09,.98))
        flex = 2.4*(1.-squeezed)
    elif clip in ('Block', 'Parry', 'Parry1', 'Parry2'):
        squeezed = ease(u,.03,.29)*(1.-ease(u,.68,.97))
        flex = 2.2*(1.-squeezed)
    elif clip in ('Death', 'Hit', 'Stagger'):
        release = ease(u,.13,.43)
        if clip != 'Death':
            release *= .22*(1.-ease(u,.5,1.))
        flex = 1.2*(1.-release)
    else:
        flex = 1.5 + .9*np.sin(2.*np.pi*u+offset)
    flex = flex*tension
    if finger.string:
        # A three-finger draw leaves the little finger relaxed. The thumb stays
        # outside the nock and opposes the index instead of gripping the shaft.
        if clip.startswith('Attack'):
            flex += (5. if short else 2.)*(1.-squeezed)
        if thumb:
            return 6.+flex*.6+release*14., 4.+flex*.45+release*9.
        return flex + (10. if short else 0.) + release*(39. if short else 62.), (k-1.5)*(.16*flex+release*3.)
    if role.endswith('_archer'):
        # The bow stays seated against the web of the hand as the string departs.
        release *= .095
    if finger.left and not role.endswith('_archer') and clip != 'Death':
        release *= .40
    if thumb:
        return flex + release*12., .5*flex + release*6.
    return flex + release*33., (k-1.5)*(.17*flex + release*1.9)


def rotation(axis, degrees):
    """Vectorized Rodrigues rotations about one unit axis, one per animation row."""
    x, y, z = axis
    skew = np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
    t = np.deg2rad(degrees)[:,None,None]
    return np.eye(3) + np.sin(t)*skew + (1.-np.cos(t))*(skew@skew)


def profile(finger, role, t):
    """Local axisymmetric contact envelopes in metres, including raised wraps."""
    if finger.string:
        return .0024
    if role.startswith('rider') or role == 'rider':
        # Doubled leather loop, nine overwraps and both metal keepers.
        base = np.interp(t, [-.075,-.051,.053,.070], [.013,.016,.016,.013])
        d = t - .0125*np.clip(np.rint(t/.0125),-4,4)
        wrap = np.interp(d, [-.004,-.002,.004,.0041], [.015,.0165,.016,.015])
        keeper = np.minimum(np.abs(t+.060), np.abs(t-.056))
        return np.maximum(np.maximum(base,wrap), np.interp(keeper,[.004,.006],[.018,.016]))
    if role.endswith('_archer'):
        core = np.interp(t,[-.095,-.063,.041,.059,.067], [.018,.017,.016,.018,.014])
        ring = np.clip(np.rint((t+.078)/.0105),0,12)
        wrap = np.interp(t+.078-.0105*ring,[-.002,.0001,.002],[.015,.0176,.015])
        return np.maximum(core,wrap)
    if finger.left:
        return .015  # Shield crossbar.
    if role.endswith('_spearman'):
        # The grip has a 14 mm ash shaft, a 16 mm hide sleeve and 34 helical turns.
        return .0165 + .28 * .0055
    # Outer envelope of the fourteen helical sword wraps.
    return np.interp(t,[-.094,-.04252,.04016,.062],[.016,.014,.016,.017]) + .0017


def sample_pads(finger, bend, splay):
    """Same two-weight linear blend skinning that the vertex shader uses."""
    count = len(bend)
    links = np.broadcast_to(np.eye(4)[:3],(count,4,3,4)).copy()
    gains = (.50,.74,.68) if finger.digit == 4 else (.48,1.,.81)
    for i, pivot in enumerate(finger.pivots-finger.origin):
        r = rotation(finger.bend, bend*gains[i])
        if not i:
            r = rotation(finger.spread, splay) @ r
        a, b = links[:,i], links[:,i+1]
        b[:,:,:3] = a[:,:,:3] @ r
        b[:,:,3] = a[:,:,3] + (a[:,:,:3]-b[:,:,:3]) @ pivot
    return finger.samples @ links.transpose(0,1,3,2).reshape(count,16,3)


def clearance(finger, role, points, strings=None):
    """Signed pad separation from the object surface, one minimum per pose."""
    if strings is not None:
        # Project onto each half-string in actual draw pose, taking the nearer.
        gap = np.inf
        for base, axis in strings:
            q = points - base[:,None,:]
            d = np.clip(np.einsum('nki,ni->nk',q,axis),0.,.08)
            delta = q - d[:,:,None]*axis[:,None,:]
            gap = np.minimum(gap,np.einsum('nki,nki->nk',delta,delta).min(1))
        return np.sqrt(gap)-.0024
    t = points @ finger.axis
    rr = np.einsum('nki,nki->nk', points, points) - t*t
    return (np.sqrt(np.maximum(0.,rr)) - profile(finger,role,t)).min(1)


def contact_limit(finger, role, splay, strings=None):
    # Search along the coupled tendon excursion, stopping on first pad contact.
    # Precompute a small angular table for rigid grips; the bow string changes
    # every row, so its two segments must be sampled directly.
    if strings is None:
        if not hasattr(finger,'limits'):
            finger.limits = {}
        if role in finger.limits:
            return np.interp(splay,*finger.limits[role])
        angles = np.linspace(-4.,8.,25)
    else:
        angles = splay
    lo = np.full(len(angles),-14.)
    hi = np.full(len(angles),42. if finger.string else 24.)
    for _ in range(12):
        mid = .5*(lo+hi)
        gap = clearance(finger,role,sample_pads(finger,mid,angles),strings)
        lo = np.where(gap < 0., mid, lo)
        hi = np.where(gap < 0., hi, mid)
    if strings is None:
        finger.limits[role] = (angles,hi)
        return np.interp(splay,angles,hi)
    return hi


def grasp(finger, matrices, u, clip, role, pressure):
    flex,splay = motion(finger,u,clip,role)
    if pressure is None:
        pressure = u if clip == 'Pull' else np.clip(.94-.17*flex, .15,.98)
    p = np.clip(np.broadcast_to(pressure, u.shape),0.,1.)
    strength = p*p*(3.-2.*p)
    strings = None
    if finger.string:
        # Thumb and little finger do not take the load on a split-finger draw.
        if finger.digit in (0,4):
            return flex + (1.-strength)*3., splay
        if matrices.shape[1] >= 31:
            hand = matrices[:,finger.hand]
            inv = hand[:,:,:3].transpose(0,2,1)
            strings = []
            for j in (29,30):
                base = np.einsum('nij,nj->ni',inv, matrices[:,j,:,3]-hand[:,:,3])
                axis = np.einsum('nij,nj->ni',inv, matrices[:,j,:,1])
                axis /= np.maximum(np.linalg.norm(axis,axis=1,keepdims=True),1.e-8)
                strings.append((base,axis))
    spread = splay*(1.-.8*strength)
    limit = contact_limit(finger,role,spread,strings)
    # Leather yields a little as the fingers tighten. Choose the tendon
    # excursion that closes the measured gap, retaining breathing at low load.
    if finger.string and clip.startswith('Attack'):
        # The line flies out of reach. Continue from the last measured hook
        # angle until the new shaft is nocked, avoiding a one-frame fist.
        attached = (u <= .625) | (u >= .92)
        coast = np.interp(u,u[attached],limit[attached])
        limit = np.maximum(limit,coast)
    give = .18 if finger.string else .38
    # An unloaded grip still supports weight through index and thumb.
    slack = (0.,5.,2.,.32,0.) if finger.string else (9.,6.,3.,.18,.42)
    relaxed = limit + slack[finger.digit] + np.minimum(flex*.28,1.5)
    loaded = relaxed + strength*(limit - give - relaxed)
    # Preserve deliberate release and separation even under held input.
    if finger.string and clip.startswith('Attack'):
        delay = .003*(3-finger.digit)
        release = ease(u,.625+delay,.677+delay)*(1.-ease(u,.846,.925))
        loaded = loaded + np.maximum(66.-loaded,0.)*release
        spread = spread*(1.-release) + splay*release
    elif clip == 'Death':
        loaded = np.maximum(loaded, flex)
    elif clip == 'Hit':
        loaded += np.maximum(flex-1.,0.)*.6
    return loaded,spread


def animate(arms, matrices, clip, role, pressure=None):
    """Extend an NxJx3x4 clip. Pressure can be a scalar or a length-N vector."""
    count, joints, h, w = matrices.shape
    assert 0 < joints <= FIRST and (h,w) == (3,4)
    out = np.broadcast_to(np.eye(3,4,dtype='<f4'),(count,LIMIT,3,4)).copy()
    out[:, :joints] = matrices
    if isinstance(clip, dict):
        clip = clip['name']
    if isinstance(clip, bytes):
        clip = clip.split(b'\0')[0].decode()
    u = np.linspace(0.,1.,count)
    used = set()
    for finger in arms.fingers:
        assert 0 <= finger.hand < joints and finger.first not in used
        used.add(finger.first)
        bend,splay = grasp(finger,matrices,u,clip,role,pressure)
        parent = out[:,finger.hand]
        gains = (.50, .74, .68) if finger.digit == 4 else (.48, 1., .81)
        for i,pivot in enumerate(finger.pivots):
            local = rotation(finger.bend, bend*gains[i])
            if i == 0:
                local = rotation(finger.spread, splay) @ local
            joint = out[:,finger.first+i]
            joint[:,:,:3] = parent[:,:,:3] @ local
            joint[:,:,3] = parent[:,:,3] + (parent[:,:,:3]-joint[:,:,:3]) @ pivot
            parent = joint
    assert np.isfinite(out).all()
    return out
