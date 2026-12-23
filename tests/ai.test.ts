import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EnemyBrain, minLaunchSpeed, solveLowArc } from '../src/game/ai.ts';
import { launch, stepProjectile } from '../src/game/physics.ts';

const G = 9.81;

function seeded(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return (s + 0.5) / 4294967296;
  };
}

/** height of the projectile when it reaches horizontal distance dx */
function heightAt(dx: number, speed: number, angle: number): number {
  const p = launch(0, 0, speed, angle, 1);
  while (p.x < dx && p.y > -50) stepProjectile(p, G, 1 / 600);
  return p.y;
}

test('solveLowArc hits the target exactly', () => {
  for (const [dx, dy, v] of [[18, 0, 16], [18, 0.3, 20], [18, -0.4, 25], [10, 2, 14]]) {
    const a = solveLowArc(dx, dy, v, G);
    assert.ok(a !== null);
    assert.ok(Math.abs(heightAt(dx, v, a!) - dy) < 0.06, `dx=${dx} dy=${dy} v=${v}`);
  }
});

test('solveLowArc returns null when out of range, minLaunchSpeed is the threshold', () => {
  const vmin = minLaunchSpeed(18, 0, G);
  assert.equal(solveLowArc(18, 0, vmin * 0.97, G), null);
  assert.notEqual(solveLowArc(18, 0, vmin * 1.03, G), null);
});

test('enemy plan error shrinks with difficulty (hard is tighter than easy)', () => {
  const spread = (d: 'easy' | 'normal' | 'hard') => {
    const b = new EnemyBrain(d, seeded(42));
    let sum = 0;
    for (let i = 0; i < 400; i++) {
      const p = b.plan(18, 0.3, 0.9, G);
      const ideal = solveLowArc(18, p.target === 'head' ? 0.9 : 0.3, p.speed, G) ?? p.angle;
      sum += Math.abs(p.angle - ideal);
    }
    return sum / 400;
  };
  const e = spread('easy'), n = spread('normal'), h = spread('hard');
  assert.ok(e > n && n > h, `easy ${e} > normal ${n} > hard ${h}`);
});

test('enemy learns: error scale drops after misses, resets on new match, floors at the minimum', () => {
  const b = new EnemyBrain('normal', seeded(1));
  b.observe(false);
  b.observe(false);
  assert.ok(Math.abs(b.errorScale - 0.85 * 0.85) < 1e-9);
  b.observe(true);
  assert.ok(Math.abs(b.errorScale - 0.85 * 0.85) < 1e-9, 'a hit does not change accuracy');
  b.reset();
  assert.equal(b.errorScale, 1);
});

test('easy enemy never aims for the head, hard sometimes does', () => {
  const easy = new EnemyBrain('easy', seeded(3));
  const hard = new EnemyBrain('hard', seeded(3));
  let easyHeads = 0, hardHeads = 0;
  for (let i = 0; i < 300; i++) {
    if (easy.plan(18, 0.3, 0.9, G).target === 'head') easyHeads++;
    if (hard.plan(18, 0.3, 0.9, G).target === 'head') hardHeads++;
  }
  assert.equal(easyHeads, 0);
  assert.ok(hardHeads > 40 && hardHeads < 150, `hard headshot tries ${hardHeads}`);
});

test('planned speed is always within the bow limits', () => {
  const b = new EnemyBrain('hard', seeded(9));
  for (let i = 0; i < 200; i++) {
    const p = b.plan(18, 0.3, 0.9, G);
    assert.ok(p.speed > 5 && p.speed < 28);
  }
});
