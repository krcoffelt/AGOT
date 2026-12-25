// The mounted scan is in saddle space, in metres. The mount baker samples
// these same local joints, including the shoulder and hip pivots.
import * as T from 'three';
import { stroke } from './flightMotion.js';

const v = (x,y,z) => new T.Vector3(x,y,z);
export function knightRig() {
  const bones = [], pivots = [];
  function joint(name, parent, p) {
    const b = new T.Bone();
    b.name = name;
    b.position.copy(p);
    if (parent) {
      b.position.sub(pivots[bones.indexOf(parent)]);
      parent.add(b);
    }
    bones.push(b);
    pivots.push(p);
    return b;
  }
  const seat = joint('Saddle', null, v(0,0,0));
  const body = joint('Rider', seat, v(0,.21,0));
  const head = joint('Visor', body, v(0,.8,.03));
  const limbs = [-1,1].map(s => {
    const suffix = s < 0 ? 'R' : 'L';
    const upper = joint('Sleeve'+suffix, body, v(.237*s,.689,.013));
    const elbow = joint('Elbow'+suffix, upper, v(.327*s,.482,.124));
    const wrist = joint('Wrist'+suffix, elbow, v(.284*s,.527,.379));
    const hip = joint('Thigh'+suffix, seat, v(.144*s,.216,.013));
    const knee = joint('Knee'+suffix, hip, v(.507*s,.324,.34));
    const boot = joint('Boot'+suffix, knee, v(.49*s,.062,.516));
    const stirrup = v(0,-.045,.084);
    const anchor = v(.49*s,.062,.516).add(stirrup);
    return {s, upper, elbow, wrist, hip, knee, boot, stirrup, anchor};
  });
  seat.updateMatrixWorld(true);
  const skeleton = new T.Skeleton(bones);
  function pose(bank, speed, yaw, pitch, upright=0, phase=0, effort=0) {
    const load = effort * stroke(phase - .125);
    const lag = effort * stroke(phase - .205);
    // Let the trunk compress over the saddle. The gaze follows later and
    // counter-rotates against the rider's lean.
    body.position.set(.015*bank, .21-.011*load, .008*lag);
    body.rotation.set(.145*speed-.19*upright+.065*load, .14*yaw, -.21*bank);
    head.rotation.set(-.09*speed-.48*pitch-.049*lag, .54*yaw, .12*bank);
    const identity = new T.Quaternion();
    for (const {s, upper, elbow, wrist, hip, knee, boot, stirrup, anchor} of limbs) {
      const pull = s * (.19*bank+.07*yaw);
      // Rotate the heel about a fixed contact under the ball of the foot.
      // Solve the knee outward, leaving both leg lengths unchanged.
      hip.position.y = .216-.009*load;
      const heel = new T.Quaternion().setFromEuler(new T.Euler(.105*lag-.055*speed, s*.036*load, -.04*bank));
      const ankle = anchor.clone().sub(stirrup.clone().applyQuaternion(heel));
      const pole = knee.position.clone().add(v(.04*bank+.034*s*load,.012*lag,0));
      solveLimb(hip,knee,boot,hip.position,ankle,pole,identity);
      boot.quaternion.copy(knee.quaternion).invert().multiply(hip.quaternion.clone().invert()).multiply(heel);
      // Solve in seat space so the hands stay at the leather loops while
      // the torso pitches. The elbow follows the outside of the rib cage.
      const shoulder = upper.position.clone().applyQuaternion(body.quaternion).add(body.position);
      const target = v(.284*s,.527+.035*pull-.008*lag,.379-.07*pull+.006*load);
      solveLimb(upper, elbow, wrist, shoulder, target, v((.12+.024*lag)*s,-.25,-.11), body.quaternion);
      wrist.quaternion.copy(elbow.quaternion).invert().multiply(upper.quaternion.clone().invert())
        .multiply(body.quaternion.clone().invert()).multiply(new T.Quaternion().setFromEuler(new T.Euler(.09*lag,pull,0)));
    }
  }
  return {seat, body, head, skeleton, bones, pivots, pose};
}

// Two rigid links. The bend plane is independent of the parent rotation.
export function solveLimb(upper, lower, end, root, goal, pole, parent) {
  const a = lower.position.length(), b = end.position.length();
  const axis = goal.clone().sub(root);
  const r = T.MathUtils.clamp(axis.length(), Math.abs(a-b)+.001, (a+b)*.997);
  axis.normalize();
  const along = (a*a-b*b+r*r)/(2*r);
  const bend = pole.clone().addScaledVector(axis,-pole.dot(axis)).normalize();
  const toJoint = bend.multiplyScalar(Math.sqrt(Math.max(0,a*a-along*along))).addScaledVector(axis,along);
  const q = new T.Quaternion().setFromUnitVectors(lower.position.clone().normalize(),toJoint.clone().normalize());
  upper.quaternion.copy(parent).invert().multiply(q);
  lower.quaternion.copy(q).invert().multiply(new T.Quaternion().setFromUnitVectors(
    end.position.clone().normalize(),axis.multiplyScalar(r).sub(toJoint).normalize()));
}

// Blend across the bent cuffs and knees. Keep the long weapon rigid in the
// fist and the saddle stationary. The cloak has its own wind deformation.
export function weightKnight(geo, saddle) {
  const p = geo.attributes.position;
  const ids = new Uint16Array(p.count*4), weights = new Float32Array(p.count*4);
  const smooth = T.MathUtils.smoothstep;
  for (let i=0; i<p.count; ++i) {
    const x = Math.abs(p.getX(i)), y = p.getY(i), z = p.getZ(i);
    const arm = p.getX(i)<0 ? 3 : 9, leg = arm+3;
    const base = smooth(y,.14,.46);
    const helmet = smooth(y,.77,.88)*(1-smooth(z,.19,.33));
    const sleeve = smooth(y,.385,.49)*smooth(z,-.14,.02)*
      Math.max(smooth(x,.166,.255),smooth(z,.22,.34));
    const thigh = smooth(x,.16,.32)*(1-smooth(y,.36,.49))*smooth(z,-.16,.08);
    const influences = [];
    function chain(first, total, mid, tip) {
      influences.push([first,total*(1-mid)], [first+1,total*mid*(1-tip)], [first+2,total*mid*tip]);
    }
    chain(arm,sleeve,Math.max(smooth(z,.08,.207),1-smooth(y,.44,.54)),smooth(z,.304,.414));
    chain(leg,thigh,smooth(z-.47*y,.116,.28),1-smooth(y,.036,.126));
    chain(0,1-Math.max(sleeve,thigh),base,helmet);
    influences.sort((a,b)=>b[1]-a[1]);
    const sum = influences.slice(0,4).reduce((n,k)=>n+k[1],0);
    for (let j=0; j<4; ++j) {
      ids[4*i+j] = saddle ? 0 : influences[j][0];
      weights[4*i+j] = saddle ? Number(j===0) : influences[j][1]/sum;
    }
  }
  geo.setAttribute('skinIndex',new T.BufferAttribute(ids,4));
  geo.setAttribute('skinWeight',new T.BufferAttribute(weights,4));
}
