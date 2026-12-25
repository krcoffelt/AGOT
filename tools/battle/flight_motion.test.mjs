// Run with node --test tools/battle/flight_motion.test.mjs
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {foldWings, stroke, recovery} from '../../src/dragon/flightMotion.js';

test('fold has a continuous onset and carries momentum through a reversal', () => {
  const pose = {tuck: 0};
  foldWings(pose, 1, 1/60);
  assert.ok(pose.tuck > 0 && pose.tuck < .005);
  const before = pose.tuck;
  foldWings(pose, 0, 1/60);
  assert.ok(pose.tuck > before);
  foldWings(pose, 0, 4);
  assert.ok(pose.tuck >= 0 && pose.tuck < 1e-8);
});

test('dive and release converge to the same pose at different frame rates', () => {
  function simulate(hz) {
    const pose = {tuck: 0};
    const samples = [];
    for (const target of [.95, .15, .68, 0]) {
      for (let i=0; i<hz/2; ++i) {
        foldWings(pose, target, 1/hz);
        assert.ok(pose.tuck >= 0 && pose.tuck <= 1);
      }
      samples.push(pose.tuck, pose.tuckRate);
    }
    return samples;
  }
  const reference = simulate(60);
  for (const rate of [24, 30, 120, 144]) {
    simulate(rate).forEach((value, i) => assert.ok(Math.abs(value-reference[i]) < 1e-10));
  }
});

test('power and recovery match in position and velocity across the loop seam', () => {
  for (const motion of [stroke, recovery]) {
    const h = 1e-6;
    for (const offset of [0, -.065, -.135, -.23]) {
      const start = motion(offset), end = motion(offset+1);
      assert.ok(Math.abs(start-end) < 1e-10);
      const velocityJump = (motion(offset+h)-start-end+motion(offset+1-h))/h;
      assert.ok(Math.abs(velocityJump) < .0002);
    }
  }
});
