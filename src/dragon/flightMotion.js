// One continuous phase through the power stroke and recovery. The lower
// reversal falls at 45% of the cycle with no change of curve at the seam.
export function strokeAngle(phase) {
  const a = 2 * Math.PI * phase;
  return a + .16 * (1 - Math.cos(a));
}
export const stroke = phase => Math.cos(strokeAngle(phase));

// The wrist starts to fold a little after the elbow. A raised cosine
// keeps acceleration continuous when the membrane takes up the load.
export function recovery(phase) {
  return (.5 - .5 * Math.sin(strokeAngle(phase))) ** 4;
}

// A dive command can change in one frame. Keep angular velocity through
// reversals so the long extremities do not snap as the shoulder folds.
// Exact critically damped response for a constant target over dt.
export function foldWings(pose, target, dt) {
  const speed = 6;
  const x = pose.tuck - target;
  const v = pose.tuckRate ?? 0;
  const step = (v + speed*x)*dt;
  const decay = Math.exp(-speed*dt);
  pose.tuck = target + (x + step)*decay;
  pose.tuckRate = (v - speed*step)*decay;
}

// Pass steering along the tail instead of moving its full length at once.
// The implicit filter preserves the mean delay per link across frame rates.
export function trailTurn(chain, i, dt, pose) {
  const prev = i ? chain[i-1] : pose;
  const link = chain[i] ??= { yawRate: prev.yawRate, pitchRate: prev.pitchRate, brake: prev.brake };
  const k = dt / (.082 + dt);
  link.yawRate += (prev.yawRate - link.yawRate) * k;
  link.pitchRate += (prev.pitchRate - link.pitchRate) * k;
  link.brake += (prev.brake - link.brake) * k;
  return link;
}
