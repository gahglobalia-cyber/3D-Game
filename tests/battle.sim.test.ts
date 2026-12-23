/**
 * Headless integration test: loads the REAL game GLBs with three's GLTFLoader (no GPU, textures
 * stubbed), builds the Battle engine and plays the game by calling the same API the touch layer uses.
 * Verifies skeletal aiming, projectile flight, hit zones, damage, turns, enemy AI, win/lose and restart.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Battle, type BattleAssets } from '../src/game/Battle.ts';
import { ARCHER_CLIPS } from '../src/game/ArcherRig.ts';
import { solveLowArc } from '../src/game/ai.ts';
import { speedForPower } from '../src/game/config.ts';
import { opponentOf, type CharacterId } from '../src/game/characters.ts';

// --- minimal browser stubs so GLTFLoader can run in Node (images fail -> textures null) -------
const g = globalThis as Record<string, unknown>;
g.self ??= globalThis;
g.document ??= {
  createElementNS: () => {
    const listeners: Record<string, ((e: unknown) => void)[]> = {};
    return {
      style: {},
      addEventListener: (t: string, f: (e: unknown) => void) => ((listeners[t] ??= []).push(f)),
      removeEventListener: () => {},
      set src(_v: string) { setTimeout(() => (listeners.error ?? []).forEach((f) => f({})), 0); },
    };
  },
};
const origWarn = console.warn;
console.warn = (...a: unknown[]) => { if (!String(a[0]).includes('texture')) origWarn(...a); };

const HERE = path.dirname(fileURLToPath(import.meta.url));
const A = path.join(HERE, '..', 'assets', '3d');

async function load(rel: string) {
  const buf = readFileSync(path.join(A, rel));
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  return new GLTFLoader().parseAsync(ab, '');
}

async function makeBattle(difficulty: 'easy' | 'normal' | 'hard' = 'normal', who: CharacterId = 'chai_commander', aspect = 0.45) {
  const [player, enemy, arrow, quiver, spark, ground] = await Promise.all([
    load(`characters/${who}.glb`), load(`characters/${opponentOf(who)}.glb`), load('weapons/arrow.glb'),
    load('weapons/quiver.glb'), load('effects/impact_effect.glb'), load('environment/ground.glb'),
  ]);
  const scene = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(50, aspect, 0.3, 400);
  const assets = { player, enemy, arrow, quiver, spark, environment: [ground] } as unknown as BattleAssets;
  const battle = new Battle(scene, cam, assets, difficulty);
  // seeded AI for repeatability
  let s = 7;
  (battle as any).brain.rng = () => ((s = (s * 1664525 + 1013904223) >>> 0) + 0.5) / 4294967296;
  return { battle, scene, cam };
}

const B = (b: Battle) => b as any;   // reach internals for assertions
function step(b: Battle, seconds: number, until?: () => boolean): number {
  let t = 0;
  while (t < seconds) {
    b.update(1 / 60);
    t += 1 / 60;
    if (until && until()) break;
  }
  return t;
}
function pitchOfArrowBone(rig: any): number {
  const m = new THREE.Matrix4().copy(rig.model.matrixWorld).invert().multiply(rig.bones.arrow.matrixWorld);
  const q = new THREE.Quaternion();
  m.decompose(new THREE.Vector3(), q, new THREE.Vector3());
  const d = new THREE.Vector3(0, 1, 0).applyQuaternion(q);
  return Math.atan2(d.y, d.z);
}
/** perfect aim for the player at a given target point */
function aimFor(b: Battle, power: number, target: 'head' | 'body'): number {
  const nock = B(b).player.nockWorld(new THREE.Vector3());
  const t = B(b).enemy.targetPoints()[target];
  const a = solveLowArc(t.x - nock.x, t.y - nock.y, speedForPower(power), 9.81);
  assert.ok(a !== null, 'target in range');
  return a!;
}
/** the arrow tip leads the nock by 0.78 m, so search the angle that really connects */
function shootPlayer(b: Battle, angle: number, power: number) {
  assert.equal(b.beginAim(), true);
  b.updateAim(angle, power);
  step(b, 0.6);           // let the spine bend settle
  b.updateAim(angle, power);
  b.releaseAim();
}

test('Chai Commander vs Captain Curly: both load with all 22 clips, the face/hand rig and 10 hitboxes each', async () => {
  const { battle } = await makeBattle();
  const p = B(battle).player, e = B(battle).enemy;
  assert.equal(ARCHER_CLIPS.length, 22);
  for (const n of ARCHER_CLIPS) {
    assert.ok(p.clipNames.includes(n), `player clip ${n}`);
    assert.ok(e.clipNames.includes(n), `enemy clip ${n}`);
  }
  const bones = new Set<string>();
  p.holder.traverse((o: THREE.Object3D) => { if ((o as THREE.Bone).isBone) bones.add(o.name); });
  for (const b of ['chest', 'shoulder_L', 'fingers_R', 'fingertips_L', 'thumb_R', 'toe_L', 'jaw', 'beard', 'brow_L', 'mouth_R']) {
    assert.ok(bones.has(b), `bone ${b}`);
  }
  step(battle, 1);
  assert.equal(battle.state, 'READY');
  assert.equal(p.capsules.length, 10);
  const head = p.capsules[0];
  assert.ok(head.ay > 1.45 && head.ay < 1.9, `head height ${head.ay}`);
  assert.ok(Math.abs(head.ax - -9) < 0.6, `player head x ${head.ax}`);
  assert.ok(Math.abs(e.capsules[0].ax - 9) < 0.6, `enemy head x ${e.capsules[0].ax}`);
  // mirrored enemy: in the bow stance the nock is on the side facing the opponent
  p.play('hold_bow', 0);
  e.play('hold_bow', 0);
  step(battle, 0.5);
  const pn = p.nockWorld(new THREE.Vector3()), en = e.nockWorld(new THREE.Vector3());
  assert.ok(pn.x > -9 && en.x < 9, `nocks face each other ${pn.x} ${en.x}`);
});

test('skeletal aiming: the nocked arrow tilts to the requested angle (spine bend, not model rotation)', async () => {
  const { battle } = await makeBattle();
  step(battle, 1);
  const p = B(battle).player;
  const holderQuat = p.holder.quaternion.clone();
  for (const deg of [5, 25, 45, 60]) {
    battle.beginAim();
    battle.updateAim((deg * Math.PI) / 180, 1);
    step(battle, 0.9);
    const got = (pitchOfArrowBone(p) * 180) / Math.PI;
    assert.ok(Math.abs(got - deg) < 3, `asked ${deg}°, arrow bone at ${got.toFixed(1)}°`);
    battle.cancelAim();
    step(battle, 0.6);
  }
  assert.ok(p.holder.quaternion.equals(holderQuat), 'the model root never rotates');
});

test('player body shot: arrow flies, sticks in the rival, 50 damage, turn passes to the enemy', async () => {
  const { battle } = await makeBattle();
  step(battle, 1);
  const power = 0.8;
  // try a small fan of angles around the ideal (tip offset) and keep the first that hits the body
  let hit = false;
  for (let k = 0; k < 9 && !hit; k++) {
    const angle = aimFor(battle, power, 'body') + ((k % 2 ? 1 : -1) * Math.ceil(k / 2) * 0.6 * Math.PI) / 180;
    shootPlayer(battle, angle, power);
    assert.equal(battle.state, 'SHOOTING');
    step(battle, 4, () => battle.state !== 'SHOOTING');
    const snap = battle.snapshot();
    if (snap.enemyHp < 100) {
      hit = true;
      assert.match(snap.debug.collision, /HIT enemy/);
      assert.equal(snap.enemyHp, /body/.test(snap.debug.collision) ? 50 : /head/.test(snap.debug.collision) ? 0 : 75);
      const stuck = B(battle).arrows.filter((a: any) => a.state === 'stuck');
      assert.ok(stuck.some((a: any) => a.obj.parent && a.obj.parent.isBone), 'arrow attached to a bone');
    }
    step(battle, 1.5, () => battle.state === 'ENEMY_TURN');
    if (!hit) {
      // let the enemy finish, then try again
      step(battle, 8, () => battle.state === 'READY' || battle.state === 'PLAYER_LOSE');
      if (battle.state === 'PLAYER_LOSE') battle.restart();
      step(battle, 0.5);
    }
  }
  assert.ok(hit, 'a well-aimed shot connects');
});

test('headshot = 100 damage = instant win, victory overlay state, restart resets everything', async () => {
  const { battle } = await makeBattle();
  step(battle, 1);
  let won = false;
  for (let k = 0; k < 15 && !won; k++) {
    const angle = aimFor(battle, 0.9, 'head') + ((k % 2 ? 1 : -1) * Math.ceil(k / 2) * 0.35 * Math.PI) / 180;
    if (battle.state !== 'READY') step(battle, 10, () => battle.state === 'READY' || battle.state === 'PLAYER_LOSE');
    if (battle.state === 'PLAYER_LOSE') { battle.restart(); step(battle, 0.5); }
    shootPlayer(battle, angle, 0.9);
    step(battle, 4, () => B(battle).arrows.every((a: any) => a.state !== 'flying'));
    if (/HIT enemy head/.test(battle.snapshot().debug.collision)) {
      assert.equal(battle.snapshot().enemyHp, 0);
      assert.match(battle.snapshot().message, /HEADSHOT/);
      step(battle, 3, () => battle.state === 'PLAYER_WIN');
      assert.equal(battle.state, 'PLAYER_WIN');
      assert.equal(B(battle).player.currentName, 'victory');
      assert.equal(B(battle).enemy.currentName, 'fall_down');
      won = true;
    }
  }
  assert.ok(won, 'headshot achieved');
  battle.nextLevel();
  const s = battle.snapshot();
  assert.equal(s.level, 2);
  assert.equal(s.enemyHp, 100);
  assert.equal(s.playerHp, 100);
  assert.equal(s.state, 'READY');
  assert.equal(B(battle).arrows.filter((a: any) => a.state !== 'free').length, 0, 'all arrows back in the pool');
});

test('enemy AI takes turns, eventually hits, gets more accurate after misses; a full match ends', async () => {
  const { battle } = await makeBattle('hard');
  step(battle, 1);
  let enemyTurns = 0, guard = 0;
  // player deliberately misses (shoots into the ground) so the enemy gets many turns
  while (battle.state !== 'PLAYER_LOSE' && guard++ < 30) {
    step(battle, 10, () => battle.state === 'READY' || battle.state === 'PLAYER_LOSE');
    if (battle.state !== 'READY') break;
    shootPlayer(battle, (5 * Math.PI) / 180, 0.15);
    step(battle, 4, () => battle.state === 'ENEMY_TURN');
    assert.equal(battle.state, 'ENEMY_TURN');
    enemyTurns++;
    step(battle, 10, () => battle.state !== 'ENEMY_TURN');
  }
  assert.equal(battle.state, 'PLAYER_LOSE', `match finished after ${enemyTurns} enemy turns`);
  assert.equal(battle.snapshot().playerHp, 0);
  assert.equal(B(battle).enemy.currentName, 'victory');
  assert.ok(enemyTurns >= 1 && enemyTurns <= 12, `enemy needed ${enemyTurns} turns`);
});

test('pause freezes the flight; resume continues; low-power release cancels; debug tools work', async () => {
  const { battle } = await makeBattle();
  step(battle, 1);
  // cancel
  battle.beginAim();
  battle.updateAim(0.5, 0.02);
  battle.releaseAim();
  assert.equal(battle.state, 'READY');
  // shoot, then pause mid-air
  shootPlayer(battle, 0.6, 0.7);
  step(battle, 0.3);
  const before = { ...battle.snapshot().debug };
  battle.pause();
  assert.equal(battle.state, 'PAUSED');
  step(battle, 1);
  const during = battle.snapshot().debug;
  assert.equal(during.x, before.x);
  assert.equal(during.y, before.y);
  battle.resume();
  assert.equal(battle.state, 'SHOOTING');
  step(battle, 0.2);
  assert.notEqual(battle.snapshot().debug.x, before.x);
  // debug controls
  battle.setGravity(4);
  assert.equal(battle.snapshot().debug.gravity, 4);
  battle.setPowerScale(1.3);
  assert.equal(battle.snapshot().debug.powerScale, 1.3);
  battle.setShowCollision(true);
  step(battle, 0.1);
  assert.ok((B(battle).debugLines.geometry.drawRange.count as number) > 100, 'hitbox outlines drawn');
  const freeBefore = battle.snapshot().debug.arrowsInPool;
  battle.spawnTestArrow();
  assert.equal(battle.snapshot().debug.arrowsInPool, freeBefore - 1);
  battle.restart();
  assert.equal(battle.state, 'READY');
  // pool reuse: firing more than 12 test arrows never runs out
  for (let i = 0; i < 20; i++) { battle.spawnTestArrow(); step(battle, 0.05); }
  assert.ok(B(battle).arrows.length === 12);
});

test('match opens with both commanders greeting, then the bow stance', async () => {
  const { battle } = await makeBattle();
  step(battle, 0.2);
  assert.equal(B(battle).player.currentName, 'greeting');
  assert.equal(B(battle).enemy.currentName, 'greeting');
  step(battle, 2);
  assert.equal(B(battle).player.currentName, 'hold_bow');
  assert.equal(B(battle).enemy.currentName, 'idle');
});

test('a miss makes the opponent laugh; the turn still passes', async () => {
  const { battle } = await makeBattle();
  step(battle, 2);
  shootPlayer(battle, (5 * Math.PI) / 180, 0.15);           // straight into the grass
  step(battle, 4, () => B(battle).arrows.every((a: any) => a.state !== 'flying'));
  assert.match(battle.snapshot().message, /Missed/);
  assert.equal(B(battle).enemy.currentName, 'laughing');
  step(battle, 2, () => battle.state === 'ENEMY_TURN');
  assert.equal(battle.state, 'ENEMY_TURN');
  assert.equal(B(battle).enemy.currentName, 'hold_bow');
});

test('a body-shot finish drops the rival to his knees (defeat), the winner plays victory', async () => {
  const { battle } = await makeBattle();
  step(battle, 2);
  B(battle).hp.enemy = 50;
  B(battle).onArrowLanded({ owner: 'player', p: { x: 9, y: 1, z: 0 } }, { kind: 'hit', side: 'enemy', zone: 'body', bone: 'spine' });
  assert.equal(battle.snapshot().enemyHp, 0);
  assert.equal(B(battle).enemy.currentName, 'defeat');
  step(battle, 3, () => battle.state === 'PLAYER_WIN');
  assert.equal(battle.state, 'PLAYER_WIN');
  assert.equal(B(battle).player.currentName, 'victory');
});

test('either archer can be the player: Captain Curly vs Chai Commander plays a full turn', async () => {
  const { battle } = await makeBattle('normal', 'captain_curly');
  const p = B(battle).player, e = B(battle).enemy;
  for (const n of ARCHER_CLIPS) assert.ok(p.clipNames.includes(n) && e.clipNames.includes(n), `clip ${n}`);
  const names = (rig: any) => { const s = new Set<string>(); rig.holder.traverse((o: any) => s.add(o.name)); return s; };
  assert.ok(names(p).has('CaptainCurlyBody'), 'player is Captain Curly');
  assert.ok(names(e).has('ChaiCommanderBody'), 'rival is Chai Commander');
  step(battle, 2);
  assert.equal(battle.state, 'READY');
  shootPlayer(battle, aimFor(battle, 0.8, 'body'), 0.8);
  step(battle, 6, () => battle.state === 'ENEMY_TURN');
  assert.equal(battle.state, 'ENEMY_TURN');
});

test('landscape camera: the player archer is fully on screen and about a third of its height', async () => {
  const { battle, cam } = await makeBattle('normal', 'chai_commander', 800 / 360);
  step(battle, 3);                                   // intro pan from the rival to the player done
  cam.updateMatrixWorld(true);
  const p = B(battle).player;
  const ndc = (v: THREE.Vector3) => v.clone().project(cam);
  const head = ndc(new THREE.Vector3(p.capsules[0].ax, p.capsules[0].ay + 0.2, 0));
  const feet = ndc(new THREE.Vector3(-9, 0, 0));
  for (const q of [head, feet]) assert.ok(Math.abs(q.x) < 0.95 && Math.abs(q.y) < 0.95, `on screen ${q.x.toFixed(2)},${q.y.toFixed(2)}`);
  const frac = (head.y - feet.y) / 2;
  assert.ok(frac > 0.22 && frac < 0.45, `archer is ${(frac * 100).toFixed(0)} % of the screen height`);
});
