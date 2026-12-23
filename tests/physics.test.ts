import { test } from 'node:test';
import assert from 'node:assert/strict';
import { closestSegSeg2D, headingOf, launch, sampleTrajectory, stepProjectile } from '../src/game/physics.ts';
import { damageFor, speedForPower, CONFIG } from '../src/game/config.ts';

const G = 9.81;

test('launch splits speed into vx = v cos(a), vy = v sin(a) and honours facing', () => {
  const a = Math.PI / 6;
  const p = launch(1, 2, 20, a, 1);
  assert.ok(Math.abs(p.vx - 20 * Math.cos(a)) < 1e-9);
  assert.ok(Math.abs(p.vy - 20 * Math.sin(a)) < 1e-9);
  const q = launch(0, 0, 20, a, -1);
  assert.ok(q.vx < 0 && Math.abs(q.vy - p.vy) < 1e-9);
});

test('stepProjectile: vy -= g*dt each step, matches the analytic range within 1 %', () => {
  const v = 20, a = Math.PI / 4;
  const p = launch(0, 0, v, a, 1);
  const dt = 1 / 240;
  let steps = 0;
  do {
    stepProjectile(p, G, dt);
    steps++;
  } while (p.y > 0 && steps < 100000);
  const range = (v * v * Math.sin(2 * a)) / G;
  assert.ok(Math.abs(p.x - range) / range < 0.01, `range ${p.x} vs ${range}`);
});

test('gravity only changes vertical speed', () => {
  const p = launch(0, 0, 15, 0.3, 1);
  const vx = p.vx, vy = p.vy;
  stepProjectile(p, G, 0.1);
  assert.equal(p.vx, vx);
  assert.ok(Math.abs(p.vy - (vy - G * 0.1)) < 1e-12);
});

test('sampleTrajectory stops at the ground and respects the buffer size', () => {
  const buf = new Float32Array(200);
  const n = sampleTrajectory(0, 1.4, 10, 5, G, 0.02, 10, 0, buf);
  assert.ok(n > 10 && n <= 100);
  assert.ok(buf[(n - 2) * 2 + 1] >= 0, 'second-to-last point still above ground');
  const small = new Float32Array(10);
  assert.equal(sampleTrajectory(0, 1, 10, 5, G, 0.01, 10, 0, small), 5);
});

test('closestSegSeg2D: crossing, parallel, and point cases', () => {
  const r = { dist2: 0, s: 0, t: 0 };
  closestSegSeg2D(-1, 0, 1, 0, 0, -1, 0, 1, r);
  assert.ok(r.dist2 < 1e-12 && Math.abs(r.s - 0.5) < 1e-9 && Math.abs(r.t - 0.5) < 1e-9);
  closestSegSeg2D(0, 0, 2, 0, 0, 1, 2, 1, r);
  assert.ok(Math.abs(r.dist2 - 1) < 1e-9);
  closestSegSeg2D(0, 0, 2, 0, 1, 0.3, 1, 0.3, r);   // degenerate capsule = sphere
  assert.ok(Math.abs(r.dist2 - 0.09) < 1e-9 && Math.abs(r.s - 0.5) < 1e-9);
  closestSegSeg2D(0, 0, 1, 0, 3, 0, 4, 0, r);
  assert.ok(Math.abs(r.dist2 - 4) < 1e-9 && r.s === 1 && r.t === 0);
});

test('heading follows velocity direction', () => {
  assert.ok(Math.abs(headingOf(1, 1) - Math.PI / 4) < 1e-12);
  assert.ok(Math.abs(headingOf(-1, 0) - Math.PI) < 1e-12);
});

test('damage table and power mapping', () => {
  assert.equal(damageFor('head'), 100);
  assert.equal(damageFor('body'), 50);
  assert.equal(damageFor('limb'), 25);
  assert.equal(speedForPower(0), CONFIG.minSpeed);
  assert.equal(speedForPower(1), CONFIG.maxSpeed);
  assert.equal(speedForPower(2), CONFIG.maxSpeed);
  assert.equal(speedForPower(1, 0.5), CONFIG.maxSpeed * 0.5);
});
