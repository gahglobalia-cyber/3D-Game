/**
 * The duel engine. Owns every three.js object of the battlefield and runs the game loop:
 *   state machine (READY -> AIMING -> SHOOTING -> ENEMY_TURN -> ... -> PLAYER_WIN / PLAYER_LOSE, PAUSED)
 *   arrow pool + fixed-step projectile physics + capsule hit tests
 *   trails, impact particles, trajectory guide, collision debug, camera follow
 * React never touches it per-frame: the HUD polls `snapshot()` ~10x per second.
 */
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { GLTF } from 'three-stdlib';
import { ArcherRig, type ArcherAnim, type Capsule } from './ArcherRig.ts';
import { EnemyBrain } from './ai.ts';
import { CONFIG, DIFFICULTY, damageFor, speedForPower, type Difficulty, type Zone } from './config.ts';
import { closestSegSeg2D, headingOf, launch, sampleTrajectory, stepProjectile, type Projectile, type SegResult } from './physics.ts';

export type GameState = 'READY' | 'AIMING' | 'SHOOTING' | 'ENEMY_TURN' | 'PLAYER_WIN' | 'PLAYER_LOSE' | 'PAUSED';
type Side = 'player' | 'enemy';
type Owner = Side | 'test';

export type BattleAssets = {
  player: GLTF; enemy: GLTF; arrow: GLTF; quiver: GLTF; spark: GLTF;
  environment: GLTF[];   // ground, trees, bushes, rocks, mountains
};

export type Snapshot = {
  state: GameState;
  pausedFrom: GameState | null;
  /** seconds spent in the current state (overlays wait a moment so the finish can be seen) */
  stateAge: number;
  level: number;
  difficulty: Difficulty;
  playerHp: number;
  enemyHp: number;
  angleDeg: number;
  power: number;
  speed: number;
  message: string;
  messageId: number;
  debug: {
    vx: number; vy: number; x: number; y: number; flying: number;
    gravity: number; powerScale: number; collision: string; fps: number;
    showTrajectory: boolean; showCollision: boolean; fullTrajectory: boolean; arrowsInPool: number;
    aiError: number;
    logicMs: number; renderMs: number; drawCalls: number; triangles: number;
  };
};

type ArrowSlot = {
  obj: THREE.Group;
  state: 'free' | 'flying' | 'stuck';
  owner: Owner;
  p: Projectile;
  z: number;
  usedAt: number;
  trail: Trail;
};

const POOL_SIZE = 12;
const TRAIL_POINTS = 18;
const PARTICLES = 72;
const TRAJ_POINTS = 64;

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _seg: SegResult = { dist2: 0, s: 0, t: 0 };
const _dummy = new THREE.Object3D();
const _col = new THREE.Color();

/** glTF PBR materials -> Lambert (much cheaper per pixel on low-end mobile GPUs). Cached for the
 *  app's lifetime so re-entering the game reuses the same converted materials. */
const LAMBERT = new WeakMap<THREE.Material, THREE.Material>();
function toLambert(root: THREE.Object3D): void {
  const conv = (src: THREE.Material): THREE.Material => {
    if ((src as THREE.MeshLambertMaterial).isMeshLambertMaterial) return src;
    let dst = LAMBERT.get(src);
    if (!dst) {
      const s = src as THREE.MeshStandardMaterial;
      dst = new THREE.MeshLambertMaterial({
        name: s.name, map: s.map, color: s.color, vertexColors: s.vertexColors, transparent: s.transparent,
        opacity: s.opacity, side: s.side, alphaTest: s.alphaTest, flatShading: s.flatShading,
      });
      LAMBERT.set(src, dst);
    }
    return dst;
  };
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (m.isMesh) m.material = Array.isArray(m.material) ? m.material.map(conv) : conv(m.material);
  });
}

/** Ribbon trail behind a flying arrow (camera looks down -Z, so the ribbon is built in the XY plane). */
class Trail {
  readonly mesh: THREE.Mesh;
  private pts = new Float32Array(TRAIL_POINTS * 2);
  private n = 0;
  private pos: THREE.BufferAttribute;
  private colr: THREE.BufferAttribute;
  fading = 0;
  constructor(mat: THREE.Material) {
    const g = new THREE.BufferGeometry();
    this.pos = new THREE.BufferAttribute(new Float32Array(TRAIL_POINTS * 2 * 3), 3);
    this.colr = new THREE.BufferAttribute(new Float32Array(TRAIL_POINTS * 2 * 4), 4);
    this.pos.setUsage(THREE.DynamicDrawUsage);
    this.colr.setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('position', this.pos);
    g.setAttribute('color', this.colr);
    const idx: number[] = [];
    for (let i = 0; i < TRAIL_POINTS - 1; i++) {
      const a = i * 2;
      idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
    g.setIndex(idx);
    this.mesh = new THREE.Mesh(g, mat);
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.mesh.renderOrder = 2;
  }
  reset(): void {
    this.n = 0;
    this.fading = 0;
    this.mesh.visible = false;
  }
  push(x: number, y: number): void {
    if (this.n === TRAIL_POINTS) {
      this.pts.copyWithin(0, 2);
      this.n--;
    }
    this.pts[this.n * 2] = x;
    this.pts[this.n * 2 + 1] = y;
    this.n++;
  }
  shrink(): void {
    if (this.n > 0) {
      this.pts.copyWithin(0, 2);
      this.n--;
    }
  }
  rebuild(z: number): void {
    const n = this.n;
    this.mesh.visible = n > 1;
    if (n < 2) return;
    const P = this.pos.array as Float32Array, C = this.colr.array as Float32Array;
    for (let i = 0; i < TRAIL_POINTS; i++) {
      const k = Math.min(i, n - 1);
      const x = this.pts[k * 2], y = this.pts[k * 2 + 1];
      const j = Math.min(n - 1, Math.max(1, k));
      let tx = this.pts[j * 2] - this.pts[(j - 1) * 2], ty = this.pts[j * 2 + 1] - this.pts[(j - 1) * 2 + 1];
      const l = Math.hypot(tx, ty) || 1;
      tx /= l; ty /= l;
      const f = n > 1 ? k / (n - 1) : 0;
      const w = 0.045 * f;
      const o = i * 6;
      P[o] = x - ty * w; P[o + 1] = y + tx * w; P[o + 2] = z;
      P[o + 3] = x + ty * w; P[o + 4] = y - tx * w; P[o + 5] = z;
      const a = 0.55 * f * f, c = i * 8;
      C[c] = C[c + 1] = C[c + 2] = C[c + 4] = C[c + 5] = C[c + 6] = 1;
      C[c + 3] = C[c + 7] = a;
    }
    this.pos.needsUpdate = true;
    this.colr.needsUpdate = true;
  }
}

type Particle = { alive: boolean; x: number; y: number; z: number; vx: number; vy: number; vz: number; life: number; max: number; size: number; grav: number };

export class Battle {
  private _state: GameState = 'READY';
  private stateSince = 0;
  get state(): GameState {
    return this._state;
  }
  set state(s: GameState) {
    if (s !== this._state) this.stateSince = this.clock;
    this._state = s;
  }
  private pausedFrom: GameState | null = null;
  level = 1;
  difficulty: Difficulty;
  hp: Record<Side, number> = { player: CONFIG.maxHp, enemy: CONFIG.maxHp };
  gravity: number = CONFIG.gravity;
  powerScale = 1;
  showTrajectory = true;
  fullTrajectory = false;
  showCollision = false;

  private root = new THREE.Group();
  private player: ArcherRig;
  private enemy: ArcherRig;
  private brain: EnemyBrain;
  private arrows: ArrowSlot[] = [];
  private particles: Particle[] = [];
  private particleMesh: THREE.InstancedMesh;
  private particlesActive = false;
  private trajPoints: THREE.Points;
  private trajBuf = new Float32Array(TRAJ_POINTS * 2);
  private debugLines: THREE.LineSegments;
  private shadows: THREE.Mesh[] = [];
  private sky: THREE.Mesh;
  private owned: { geometries: THREE.BufferGeometry[]; materials: THREE.Material[]; textures: THREE.Texture[] } =
    { geometries: [], materials: [], textures: [] };
  private timers: { t: number; fn: () => void }[] = [];
  private clock = 0;

  // aiming
  aimAngle = (32 * Math.PI) / 180;
  aimPower = 0;
  private lastShotAngle = (20 * Math.PI) / 180;
  private lastShotPower = 0.75;

  // enemy turn
  private enemyPhase: 'none' | 'think' | 'draw' | 'hold' | 'shot' = 'none';
  private enemyT = 0;
  private enemyPlan = { angle: 0, speed: 0 };

  // camera
  private cam: THREE.PerspectiveCamera;
  private camMode: 'player' | 'enemy' | 'follow' | 'impact' = 'player';
  private impactX = 0;
  private camX: number = CONFIG.archerX;
  private camY = 3.2;
  private followSlot: ArrowSlot | null = null;

  // HUD
  private message = '';
  private messageId = 0;
  private collisionStatus = 'none';
  private fps = 0;
  private fpsN = 0;
  private fpsT = 0;
  private lastFlight = { vx: 0, vy: 0, x: 0, y: 0 };
  private perf = { logic: 0, render: 0, calls: 0, tris: 0 };

  private scene: THREE.Scene;

  constructor(scene: THREE.Scene, camera: THREE.PerspectiveCamera, assets: BattleAssets, difficulty: Difficulty) {
    this.scene = scene;
    this.difficulty = difficulty;
    this.brain = new EnemyBrain(difficulty);
    this.cam = camera;
    camera.fov = 50;
    camera.near = 0.3;
    camera.far = 420;
    camera.updateProjectionMatrix();
    scene.add(this.root);

    // ---- sky, fog, light --------------------------------------------------------------
    const horizon = new THREE.Color('#d4ecf7');
    scene.background = horizon.clone();
    scene.fog = new THREE.Fog(horizon, 45, 175);
    this.sky = this.makeSky(horizon);
    this.root.add(this.sky);
    this.makeClouds();
    const hemi = new THREE.HemisphereLight('#e4f3ff', '#5f7f3b', 1.25);
    const sun = new THREE.DirectionalLight('#fff6e5', 2.1);
    sun.position.set(-8, 14, 10);
    this.root.add(hemi, sun);

    // ---- environment (static: freeze matrices) ----------------------------------------
    const under = this.own(new THREE.PlaneGeometry(700, 700));
    under.rotateX(-Math.PI / 2);
    const underMesh = new THREE.Mesh(under, this.own(new THREE.MeshLambertMaterial({ color: '#69b04a' })));
    underMesh.position.y = -0.5;
    underMesh.renderOrder = 8;   // drawn after the real ground -> depth test rejects the hidden part
    this.root.add(underMesh);
    for (const g of [assets.player, assets.enemy, assets.arrow, assets.quiver, ...assets.environment]) toLambert(g.scene);
    for (const g of assets.environment) {
      const s = g.scene;
      s.position.set(0, 0, 0);
      this.root.add(s);
      s.traverse((o) => {
        o.updateMatrix();
        o.matrixAutoUpdate = false;
      });
    }
    // spare quivers planted in the ground behind each archer
    for (const side of [-1, 1]) {
      const q = assets.quiver.scene.clone();
      q.position.set(side * (CONFIG.archerX + 1.25), -0.12, -0.9);
      q.rotation.set(0.18, side * 0.6, side * -0.22);
      this.root.add(q);
    }

    // ---- archers -------------------------------------------------------------------------
    this.player = new ArcherRig(assets.player.scene, assets.player.animations, -CONFIG.archerX, 1);
    this.enemy = new ArcherRig(assets.enemy.scene, assets.enemy.animations, CONFIG.archerX, -1);
    this.root.add(this.player.holder, this.enemy.holder);
    const shadowGeo = this.own(new THREE.CircleGeometry(0.62, 24));
    shadowGeo.rotateX(-Math.PI / 2);
    const shadowMat = this.own(new THREE.MeshBasicMaterial({ color: '#000000', transparent: true, opacity: 0.22, depthWrite: false }));
    for (let i = 0; i < 2; i++) {
      const m = new THREE.Mesh(shadowGeo, shadowMat);
      m.position.y = 0.03;
      m.scale.set(1.1, 1, 0.7);
      this.shadows.push(m);
      this.root.add(m);
    }

    // ---- arrow pool + trails ----------------------------------------------------------
    const trailMat = this.own(new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false }));
    for (let i = 0; i < POOL_SIZE; i++) {
      const obj = new THREE.Group();
      const model = assets.arrow.scene.clone();
      model.rotation.y = Math.PI / 2;   // arrow.glb tip points +Z -> make it point along local +X
      obj.add(model);
      obj.visible = false;
      const trail = new Trail(trailMat);
      this.root.add(obj, trail.mesh);
      this.arrows.push({ obj, state: 'free', owner: 'player', p: { x: 0, y: 0, vx: 0, vy: 0 }, z: 0, usedAt: 0, trail });
    }

    // ---- impact particles (instanced spark mesh) --------------------------------------
    let sparkGeo: THREE.BufferGeometry | null = null;
    assets.spark.scene.traverse((o) => {
      if (!sparkGeo && (o as THREE.Mesh).isMesh) sparkGeo = (o as THREE.Mesh).geometry;
    });
    const pMat = this.own(new THREE.MeshBasicMaterial({ color: '#ffffff' }));
    this.particleMesh = new THREE.InstancedMesh(sparkGeo ?? this.own(new THREE.IcosahedronGeometry(0.06)), pMat, PARTICLES);
    this.particleMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.particleMesh.frustumCulled = false;
    for (let i = 0; i < PARTICLES; i++) {
      this.particles.push({ alive: false, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, life: 0, max: 1, size: 1, grav: 1 });
      this.particleMesh.setColorAt(i, _col.set('#ffffff'));
      _dummy.scale.setScalar(0);
      _dummy.updateMatrix();
      this.particleMesh.setMatrixAt(i, _dummy.matrix);
    }
    this.root.add(this.particleMesh);

    // ---- trajectory guide (round dots) ------------------------------------------------
    const dot = this.makeDotTexture();
    const tg = this.own(new THREE.BufferGeometry());
    tg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(TRAJ_POINTS * 3), 3).setUsage(THREE.DynamicDrawUsage));
    this.trajPoints = new THREE.Points(tg, this.own(new THREE.PointsMaterial({
      size: 0.2, map: dot, transparent: true, depthWrite: false, color: '#ffffff', fog: false, alphaTest: 0.05,
    })));
    this.trajPoints.frustumCulled = false;
    this.trajPoints.visible = false;
    this.trajPoints.renderOrder = 3;
    this.root.add(this.trajPoints);

    // ---- collision debug (capsule outlines) -------------------------------------------
    const segsPerCap = 2 * 12 + 2;
    const dg = this.own(new THREE.BufferGeometry());
    dg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(20 * segsPerCap * 2 * 3), 3).setUsage(THREE.DynamicDrawUsage));
    dg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(20 * segsPerCap * 2 * 3), 3).setUsage(THREE.DynamicDrawUsage));
    this.debugLines = new THREE.LineSegments(dg, this.own(new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false, fog: false })));
    this.debugLines.frustumCulled = false;
    this.debugLines.visible = false;
    this.debugLines.renderOrder = 10;
    this.root.add(this.debugLines);

    this.restart();
    this.camX = this.cameraCentre('enemy').x;   // intro: pan from the rival to the player
  }

  // =========================================================================================
  //  public API (called from the React UI)
  // =========================================================================================
  restart(): void {
    this.timers.length = 0;
    for (const a of this.arrows) this.freeArrow(a);
    for (const p of this.particles) p.alive = false;
    this.particlesActive = true;
    this.hp.player = this.hp.enemy = CONFIG.maxHp;
    this.brain.reset(this.difficulty);
    this.brain.levelScale = Math.pow(0.88, this.level - 1);
    this.player.reset();
    this.enemy.reset();
    this.enemyPhase = 'none';
    this.followSlot = null;
    this.pausedFrom = null;
    this.aimPower = 0;
    this.collisionStatus = 'none';
    this.state = 'READY';
    this.camMode = 'player';
    // both commanders greet each other, then the player raises the bow
    this.player.play('greeting', 0.2);
    this.enemy.play('greeting', 0.2);
    this.after(1.7, () => {
      if (this.state === 'READY' && this.player.currentName === 'greeting') this.player.play('hold_bow', 0.3);
      if (this.enemy.currentName === 'greeting') this.enemy.play('idle', 0.3);
    });
    this.say(`Level ${this.level} - your turn`);
  }

  /** Short emotion (looping clip) that returns to the bow stance unless something else took over. */
  private emote(archer: ArcherRig, side: Side, clip: ArcherAnim, seconds: number): void {
    archer.relax();
    archer.play(clip, 0.15);
    this.after(seconds, () => {
      const over = this.state === 'PLAYER_WIN' || this.state === 'PLAYER_LOSE';
      if (!over && this.hp[side] > 0 && archer.currentName === clip) archer.play('hold_bow', 0.3);
    });
  }

  nextLevel(): void {
    this.level++;
    this.restart();
  }

  setDifficulty(d: Difficulty): void {
    this.difficulty = d;
    this.brain.reset(d);
  }

  pause(): void {
    if (this.state === 'PAUSED' || this.state === 'PLAYER_WIN' || this.state === 'PLAYER_LOSE') return;
    if (this.state === 'AIMING') this.cancelAim();
    this.pausedFrom = this.state;
    this.state = 'PAUSED';
  }

  resume(): void {
    if (this.state !== 'PAUSED') return;
    this.state = this.pausedFrom ?? 'READY';
    this.pausedFrom = null;
  }

  beginAim(): boolean {
    if (this.state !== 'READY') return false;
    this.state = 'AIMING';
    this.aimPower = 0;
    this.player.setNockedVisible(true);
    this.player.scrubDraw(0);
    this.player.aimAt(this.aimAngle);
    return true;
  }

  updateAim(angleRad: number, power01: number): void {
    if (this.state !== 'AIMING') return;
    const lo = (CONFIG.minAngleDeg * Math.PI) / 180, hi = (CONFIG.maxAngleDeg * Math.PI) / 180;
    this.aimAngle = Math.min(hi, Math.max(lo, angleRad));
    this.aimPower = Math.min(1, Math.max(0, power01));
    this.player.scrubDraw(this.aimPower);
    this.player.aimAt(this.aimAngle);
  }

  releaseAim(): void {
    if (this.state !== 'AIMING') return;
    if (this.aimPower < CONFIG.minPowerToShoot) {
      this.cancelAim();
      return;
    }
    this.lastShotAngle = this.aimAngle;
    this.lastShotPower = this.aimPower;
    this.state = 'SHOOTING';
    this.trajPoints.visible = false;
    const slot = this.shoot(this.player, this.aimAngle, speedForPower(this.aimPower, this.powerScale), 'player');
    this.followSlot = slot;
    this.camMode = 'follow';
  }

  cancelAim(): void {
    if (this.state !== 'AIMING') return;
    this.state = 'READY';
    this.aimPower = 0;
    this.player.relax();
    this.player.play('hold_bow', 0.2);
    this.trajPoints.visible = false;
  }

  /** Debug: fire an arrow from the player with the last angle/power. No damage, no turn change. */
  spawnTestArrow(): void {
    if (this.state === 'PAUSED') return;
    const angle = this.state === 'AIMING' ? this.aimAngle : this.lastShotAngle;
    const power = this.state === 'AIMING' ? Math.max(this.aimPower, 0.2) : this.lastShotPower;
    const nock = this.player.nockWorld(_v);
    const slot = this.takeArrow();
    this.launchSlot(slot, nock, angle, speedForPower(power, this.powerScale), 1, 'test');
    this.say(`Test arrow ${Math.round((angle * 180) / Math.PI)}° / ${Math.round(power * 100)}%`);
  }

  setGravity(g: number): void {
    this.gravity = Math.min(30, Math.max(1, Math.round(g * 100) / 100));
  }

  setPowerScale(s: number): void {
    this.powerScale = Math.min(1.8, Math.max(0.5, Math.round(s * 100) / 100));
  }

  setShowCollision(v: boolean): void {
    this.showCollision = v;
    this.debugLines.visible = v;
  }

  /** smoothed per-frame cost, shown in the debug panel */
  reportFrameTimes(logicMs: number, renderMs: number, calls: number, tris: number): void {
    this.perf.logic += (logicMs - this.perf.logic) * 0.1;
    this.perf.render += (renderMs - this.perf.render) * 0.1;
    this.perf.calls = calls;
    this.perf.tris = tris;
  }

  snapshot(): Snapshot {
    const f = this.lastFlight;
    let flying = 0, free = 0;
    for (const a of this.arrows) {
      if (a.state === 'flying') flying++;
      if (a.state === 'free') free++;
    }
    const d = DIFFICULTY[this.difficulty];
    return {
      state: this.state,
      pausedFrom: this.pausedFrom,
      stateAge: this.clock - this.stateSince,
      level: this.level,
      difficulty: this.difficulty,
      playerHp: this.hp.player,
      enemyHp: this.hp.enemy,
      angleDeg: (this.aimAngle * 180) / Math.PI,
      power: this.aimPower,
      speed: speedForPower(this.aimPower, this.powerScale),
      message: this.message,
      messageId: this.messageId,
      debug: {
        vx: f.vx, vy: f.vy, x: f.x, y: f.y, flying,
        gravity: this.gravity, powerScale: this.powerScale, collision: this.collisionStatus, fps: this.fps,
        showTrajectory: this.showTrajectory, showCollision: this.showCollision, fullTrajectory: this.fullTrajectory,
        arrowsInPool: free,
        aiError: Math.max(d.minAngleErrDeg, d.angleErrDeg * this.brain.errorScale * this.brain.levelScale),
        logicMs: this.perf.logic, renderMs: this.perf.render, drawCalls: this.perf.calls, triangles: this.perf.tris,
      },
    };
  }

  // =========================================================================================
  //  main loop
  // =========================================================================================
  update(rawDt: number): void {
    // FPS is measured even while paused
    this.fpsN++;
    this.fpsT += rawDt;
    if (this.fpsT >= 0.5) {
      this.fps = Math.round(this.fpsN / this.fpsT);
      this.fpsN = 0;
      this.fpsT = 0;
    }
    const dt = Math.min(rawDt, 1 / 20);   // after a hitch, never jump more than 50 ms
    if (this.state !== 'PAUSED') {
      this.clock += dt;
      this.runTimers(dt);
      this.updateEnemyTurn(dt);
      this.player.update(dt);
      this.enemy.update(dt);
      this.updateArrows(dt);
      this.updateParticles(dt);
    }
    this.updateTrajectory();
    if (this.showCollision) this.updateDebugLines();
    this.updateShadows();
    this.updateCamera(dt);
  }

  // =========================================================================================
  //  shooting
  // =========================================================================================
  private shoot(archer: ArcherRig, angle: number, speed: number, owner: Side): ArrowSlot {
    const nock = archer.nockWorld(_v);
    const slot = this.takeArrow();
    this.launchSlot(slot, nock, angle, speed, archer.facing, owner);
    archer.setNockedVisible(false);
    archer.play('release_arrow', 0.06, {
      onDone: () => {
        archer.relax();
        archer.setNockedVisible(true);
        if (this.hp[owner] > 0 && this.state !== 'PLAYER_WIN' && this.state !== 'PLAYER_LOSE') archer.play('hold_bow', 0.25);
      },
    });
    return slot;
  }

  private launchSlot(slot: ArrowSlot, nock: THREE.Vector3, angle: number, speed: number, facing: 1 | -1, owner: Owner): void {
    const p = launch(nock.x, nock.y, speed, angle, facing);
    slot.p = p;
    slot.z = nock.z;
    slot.owner = owner;
    slot.state = 'flying';
    slot.usedAt = this.clock;
    slot.obj.visible = true;
    slot.trail.reset();
    if (slot.obj.parent !== this.root) this.root.add(slot.obj);
    this.placeArrow(slot);
    this.collisionStatus = 'flying';
  }

  private takeArrow(): ArrowSlot {
    let best: ArrowSlot | null = null;
    for (const a of this.arrows) if (a.state === 'free') return a;
    for (const a of this.arrows) if (a.state === 'stuck' && (!best || a.usedAt < best.usedAt)) best = a;
    const slot = best ?? this.arrows[0];
    this.freeArrow(slot);
    return slot;
  }

  private freeArrow(a: ArrowSlot): void {
    a.state = 'free';
    a.obj.visible = false;
    a.trail.reset();
    if (a.obj.parent !== this.root) this.root.add(a.obj);   // detach from a bone it was stuck in
    a.obj.scale.set(1, 1, 1);
  }

  private placeArrow(a: ArrowSlot): void {
    a.obj.position.set(a.p.x, a.p.y, a.z);
    a.obj.rotation.set(0, 0, headingOf(a.p.vx, a.p.vy));
    a.obj.scale.set(1, 1, 1);
  }

  private updateArrows(dt: number): void {
    const step = CONFIG.physicsStep;
    const L = CONFIG.arrowLength;
    for (const a of this.arrows) {
      if (a.state === 'flying') {
        let remaining = dt;
        while (remaining > 1e-6 && a.state === 'flying') {
          const h = Math.min(step, remaining);
          remaining -= h;
          let sp = Math.hypot(a.p.vx, a.p.vy) || 1;
          const tx0 = a.p.x + (a.p.vx / sp) * L, ty0 = a.p.y + (a.p.vy / sp) * L;
          stepProjectile(a.p, this.gravity, h);
          sp = Math.hypot(a.p.vx, a.p.vy) || 1;
          const dx = a.p.vx / sp, dy = a.p.vy / sp;
          const tx1 = a.p.x + dx * L, ty1 = a.p.y + dy * L;
          // hit test against the opponent (test arrows check both archers except the shooter)
          const targets: Side[] = a.owner === 'player' || a.owner === 'test' ? ['enemy'] : ['player'];
          let hit: { cap: Capsule; side: Side; s: number } | null = null;
          for (const side of targets) {
            const rig = side === 'player' ? this.player : this.enemy;
            for (const c of rig.capsules) {
              closestSegSeg2D(tx0, ty0, tx1, ty1, c.ax, c.ay, c.bx, c.by, _seg);
              if (_seg.dist2 <= c.r * c.r) {
                const better = !hit || _seg.s < hit.s - 1e-3 ||
                  (Math.abs(_seg.s - hit.s) <= 1e-3 && damageFor(c.zone) > damageFor(hit.cap.zone));
                if (better) hit = { cap: c, side, s: _seg.s };
              }
            }
          }
          if (hit) {
            // place the tip at the contact point, then push it 12 cm in
            const cx = tx0 + (tx1 - tx0) * hit.s, cy = ty0 + (ty1 - ty0) * hit.s;
            a.p.x = cx - dx * (L - 0.12);
            a.p.y = cy - dy * (L - 0.12);
            this.placeArrow(a);
            a.state = 'stuck';
            a.obj.updateMatrixWorld(true);
            hit.cap.bone.attach(a.obj);   // the arrow now moves with the body part it hit
            this.burst(cx, cy, a.z, hit.cap.zone === 'head' ? 18 : 12, 'spark');
            this.onArrowLanded(a, { kind: 'hit', side: hit.side, zone: hit.cap.zone, bone: hit.cap.bone.name });
          } else if (ty1 <= CONFIG.groundY) {
            const k = ty0 > CONFIG.groundY ? (ty0 - CONFIG.groundY) / (ty0 - ty1) : 0;
            const cx = tx0 + (tx1 - tx0) * k;
            // tip goes 16 cm past the contact point into the soil; the shaft trails back along the flight line
            const depth = 0.16;
            a.p.x = cx + dx * depth - dx * L;
            a.p.y = CONFIG.groundY + dy * depth - dy * L;
            this.placeArrow(a);
            a.state = 'stuck';
            this.burst(cx, CONFIG.groundY + 0.02, a.z, 10, 'dust');
            this.onArrowLanded(a, { kind: 'ground', x: cx });
          } else if (Math.abs(a.p.x) > CONFIG.worldHalfWidth || a.p.y < -5) {
            this.freeArrow(a);
            this.onArrowLanded(a, { kind: 'out' });
          }
        }
        if (a.state === 'flying') {
          this.placeArrow(a);
          a.trail.push(a.p.x, a.p.y);
          a.trail.rebuild(a.z);
          this.lastFlight = { vx: a.p.vx, vy: a.p.vy, x: a.p.x, y: a.p.y };
        } else {
          a.trail.fading = 1;
        }
      } else if (a.trail.fading > 0) {
        a.trail.shrink();
        a.trail.shrink();
        a.trail.rebuild(a.z);
        if (!a.trail.mesh.visible) a.trail.fading = 0;
      }
    }
  }

  private onArrowLanded(a: ArrowSlot, r: { kind: 'hit'; side: Side; zone: Zone; bone: string } | { kind: 'ground'; x: number } | { kind: 'out' }): void {
    if (r.kind === 'hit') {
      const part = r.zone === 'limb' ? (/arm|hand/.test(r.bone) ? 'arm' : 'leg') : r.zone;
      this.collisionStatus = `HIT ${r.side} ${part} (${r.bone})`;
    } else {
      this.collisionStatus = r.kind === 'ground' ? `ground at x=${r.x.toFixed(2)}` : 'out of bounds';
    }
    if (a.owner === 'test') return;
    const shooter: Side = a.owner;
    const victimSide: Side = shooter === 'player' ? 'enemy' : 'player';
    let hit = false;
    if (r.kind === 'hit') {
      hit = true;
      const dmg = damageFor(r.zone);
      this.hp[victimSide] = Math.max(0, this.hp[victimSide] - dmg);
      const victim = victimSide === 'player' ? this.player : this.enemy;
      const label = r.zone === 'head' ? 'HEADSHOT!' : r.zone === 'body' ? 'Body hit' : /arm|hand/.test(r.bone) ? 'Arm hit' : 'Leg hit';
      this.say(`${label}  -${dmg}`);
      victim.relax();
      if (this.hp[victimSide] <= 0) {
        victim.setNockedVisible(false);
        // a headshot knocks him flat; a body / limb finish drops him to his knees
        victim.play(r.zone === 'head' ? 'fall_down' : 'defeat', 0.1);
      } else {
        victim.play(r.zone === 'limb' ? 'stagger' : 'hit_reaction', 0.08, {
          onDone: () => victim.play('hold_bow', 0.25),
        });
        const shooterRig = shooter === 'player' ? this.player : this.enemy;
        this.after(0.35, () => this.emote(shooterRig, shooter, 'happy', 0.9));
      }
    } else {
      this.say(shooter === 'player' ? 'Missed!' : 'Rival missed!');
      // the opponent has a good laugh at the miss
      const other = victimSide === 'player' ? this.player : this.enemy;
      if (this.hp[victimSide] > 0) this.emote(other, victimSide, 'laughing', 0.95);
    }
    if (shooter === 'enemy') this.brain.observe(hit);
    this.followSlot = null;
    this.impactX = a.p.x;          // show where the arrow ended up until the next turn starts
    this.camMode = 'impact';

    if (this.hp.enemy <= 0) {
      this.after(1.3, () => {
        this.state = 'PLAYER_WIN';
        this.camMode = 'player';
        this.player.play('victory', 0.25);
        this.say('Victory!');
      });
      return;
    }
    if (this.hp.player <= 0) {
      this.after(1.3, () => {
        this.state = 'PLAYER_LOSE';
        this.camMode = 'enemy';
        this.enemy.play('victory', 0.25);
        this.say('Defeated');
      });
      return;
    }
    this.after(CONFIG.turnPauseSeconds, () => (shooter === 'player' ? this.startEnemyTurn() : this.startPlayerTurn()));
  }

  private startPlayerTurn(): void {
    this.state = 'READY';
    this.camMode = 'player';
    if (this.hp.player > 0) this.player.play('hold_bow', 0.25);
    this.say('Your turn');
  }

  private startEnemyTurn(): void {
    this.state = 'ENEMY_TURN';
    this.camMode = 'enemy';
    this.enemyPhase = 'think';
    this.enemyT = 0;
    this.enemy.play('hold_bow', 0.25);
    this.say('Rival is aiming...');
  }

  private updateEnemyTurn(dt: number): void {
    if (this.state !== 'ENEMY_TURN' || this.enemyPhase === 'none' || this.enemyPhase === 'shot') return;
    this.enemyT += dt;
    if (this.enemyPhase === 'think' && this.enemyT >= CONFIG.enemyThinkSeconds) {
      const nock = this.enemy.nockWorld(_v2);
      const t = this.player.targetPoints();
      const plan = this.brain.plan(nock.x - t.body.x, t.body.y - nock.y, t.head.y - nock.y, this.gravity);
      this.enemyPlan = { angle: plan.angle, speed: plan.speed };
      this.enemyPhase = 'draw';
      this.enemyT = 0;
    } else if (this.enemyPhase === 'draw') {
      const k = Math.min(1, this.enemyT / CONFIG.enemyDrawSeconds);
      this.enemy.scrubDraw(k * k * (3 - 2 * k));
      this.enemy.aimAt(this.enemyPlan.angle);
      if (k >= 1) {
        this.enemyPhase = 'hold';
        this.enemyT = 0;
      }
    } else if (this.enemyPhase === 'hold' && this.enemyT >= CONFIG.enemyHoldSeconds) {
      this.enemyPhase = 'shot';
      this.followSlot = this.shoot(this.enemy, this.enemyPlan.angle, this.enemyPlan.speed, 'enemy');
      this.camMode = 'follow';
    }
  }

  // =========================================================================================
  //  effects
  // =========================================================================================
  private burst(x: number, y: number, z: number, n: number, kind: 'spark' | 'dust'): void {
    let made = 0;
    for (let i = 0; i < this.particles.length && made < n; i++) {
      const p = this.particles[i];
      if (p.alive) continue;
      made++;
      p.alive = true;
      p.x = x; p.y = y; p.z = z;
      const a = Math.random() * Math.PI * 2;
      if (kind === 'spark') {
        const s = 1.5 + Math.random() * 2.8;
        p.vx = Math.cos(a) * s; p.vy = Math.abs(Math.sin(a)) * s + 0.8; p.vz = (Math.random() - 0.5) * 2;
        p.max = 0.35 + Math.random() * 0.3; p.size = 0.7 + Math.random() * 0.8; p.grav = 0.9;
        this.particleMesh.setColorAt(i, _col.set(Math.random() < 0.5 ? '#ffd23f' : Math.random() < 0.5 ? '#ffffff' : '#ff8a3d'));
      } else {
        const s = 0.6 + Math.random() * 1.3;
        p.vx = Math.cos(a) * s; p.vy = 0.5 + Math.random() * 1.2; p.vz = (Math.random() - 0.5) * 1.4;
        p.max = 0.45 + Math.random() * 0.4; p.size = 1.1 + Math.random() * 1.3; p.grav = 0.35;
        this.particleMesh.setColorAt(i, _col.set(Math.random() < 0.5 ? '#b89468' : '#d8c3a0'));
      }
      p.life = p.max;
    }
    if (this.particleMesh.instanceColor) this.particleMesh.instanceColor.needsUpdate = true;
    this.particlesActive = true;
  }

  private updateParticles(dt: number): void {
    if (!this.particlesActive) return;
    let any = false;
    for (let i = 0; i < this.particles.length; i++) {
      const p = this.particles[i];
      if (p.alive) {
        p.life -= dt;
        if (p.life <= 0) p.alive = false;
        p.vy -= this.gravity * p.grav * dt;
        p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
        if (p.y < 0.02) { p.y = 0.02; p.vy *= -0.3; p.vx *= 0.6; }
      }
      _dummy.position.set(p.x, p.y, p.z);
      _dummy.scale.setScalar(p.alive ? p.size * (p.life / p.max) : 0);
      _dummy.rotation.set(p.life * 7, p.life * 5, 0);
      _dummy.updateMatrix();
      this.particleMesh.setMatrixAt(i, _dummy.matrix);
      any = any || p.alive;
    }
    this.particleMesh.instanceMatrix.needsUpdate = true;
    this.particlesActive = any;
  }

  private updateTrajectory(): void {
    const show = this.state === 'AIMING' && this.showTrajectory && this.aimPower >= CONFIG.minPowerToShoot;
    this.trajPoints.visible = show;
    if (!show) return;
    const nock = this.player.nockWorld(_v);
    const sp = speedForPower(this.aimPower, this.powerScale);
    const vx = sp * Math.cos(this.aimAngle), vy = sp * Math.sin(this.aimAngle);
    const maxT = this.fullTrajectory ? 6 : CONFIG.trajectoryPreviewSeconds;
    const dtS = this.fullTrajectory ? 0.06 : CONFIG.trajectoryPreviewSeconds / 14;
    const n = sampleTrajectory(nock.x, nock.y, vx, vy, this.gravity, dtS, maxT, CONFIG.groundY, this.trajBuf);
    const pos = this.trajPoints.geometry.getAttribute('position') as THREE.BufferAttribute;
    const arr = pos.array as Float32Array;
    for (let i = 0; i < n; i++) {
      arr[i * 3] = this.trajBuf[i * 2];
      arr[i * 3 + 1] = this.trajBuf[i * 2 + 1];
      arr[i * 3 + 2] = nock.z;
    }
    pos.needsUpdate = true;
    this.trajPoints.geometry.setDrawRange(1, Math.max(0, n - 1));
  }

  private updateDebugLines(): void {
    const g = this.debugLines.geometry;
    const P = (g.getAttribute('position') as THREE.BufferAttribute);
    const C = (g.getAttribute('color') as THREE.BufferAttribute);
    const pa = P.array as Float32Array, ca = C.array as Float32Array;
    let v = 0;
    const z = 0.7;
    const put = (x: number, y: number, r: number, gg: number, b: number) => {
      pa[v * 3] = x; pa[v * 3 + 1] = y; pa[v * 3 + 2] = z;
      ca[v * 3] = r; ca[v * 3 + 1] = gg; ca[v * 3 + 2] = b;
      v++;
    };
    for (const rig of [this.player, this.enemy]) {
      for (const c of rig.capsules) {
        const [r, gg, b] = c.zone === 'head' ? [1, 0.2, 0.2] : c.zone === 'body' ? [1, 0.85, 0.1] : [0.2, 0.9, 1];
        for (const [cx, cy] of [[c.ax, c.ay], [c.bx, c.by]]) {
          for (let i = 0; i < 12; i++) {
            const a0 = (i / 12) * Math.PI * 2, a1 = ((i + 1) / 12) * Math.PI * 2;
            put(cx + Math.cos(a0) * c.r, cy + Math.sin(a0) * c.r, r, gg, b);
            put(cx + Math.cos(a1) * c.r, cy + Math.sin(a1) * c.r, r, gg, b);
          }
        }
        let nx = -(c.by - c.ay), ny = c.bx - c.ax;
        const l = Math.hypot(nx, ny) || 1;
        nx = (nx / l) * c.r; ny = (ny / l) * c.r;
        put(c.ax + nx, c.ay + ny, r, gg, b); put(c.bx + nx, c.by + ny, r, gg, b);
        put(c.ax - nx, c.ay - ny, r, gg, b); put(c.bx - nx, c.by - ny, r, gg, b);
      }
    }
    P.needsUpdate = true;
    C.needsUpdate = true;
    g.setDrawRange(0, v);
  }

  private updateShadows(): void {
    const rigs = [this.player, this.enemy];
    for (let i = 0; i < 2; i++) {
      const h = rigs[i].bones.hips.getWorldPosition(_v);
      this.shadows[i].position.x = h.x;
      this.shadows[i].position.z = h.z;
    }
  }

  // =========================================================================================
  //  camera
  // =========================================================================================
  private viewSize(): { d: number; halfW: number; halfH: number } {
    const t = Math.tan(THREE.MathUtils.degToRad(this.cam.fov / 2));
    const aspect = this.cam.aspect || 0.5;
    // portrait: show at least 7.8 m across. Landscape (the normal case): show 6.4 m of height, which
    // keeps an archer ~30 % of the screen tall and still shows ~13 m across on a 2:1 phone.
    const wantHalfW = 3.9, wantHalfH = 3.2;
    const d = Math.min(24, Math.max(6, wantHalfW / (t * aspect), wantHalfH / t));
    return { d, halfW: d * t * aspect, halfH: d * t };
  }

  private cameraCentre(side: Side): { x: number; y: number } {
    const { halfW, halfH } = this.viewSize();
    const margin = 1.05;
    const x = side === 'player' ? -CONFIG.archerX - margin + halfW : CONFIG.archerX + margin - halfW;
    // put the ground ~70 % down the screen
    return { x, y: Math.max(1.6, halfH * 0.38) };
  }

  private updateCamera(dt: number): void {
    const { d, halfH } = this.viewSize();
    const pc = this.cameraCentre('player'), ec = this.cameraCentre('enemy');
    let tx = pc.x, ty = pc.y, rate = 2.6;
    if (this.camMode === 'enemy') {
      tx = ec.x;
    } else if (this.camMode === 'follow' && this.followSlot && this.followSlot.state === 'flying') {
      const p = this.followSlot.p;
      tx = Math.min(ec.x, Math.max(pc.x, p.x + p.vx * 0.14));   // lead fast arrows
      ty = Math.max(pc.y, p.y - halfH * 0.35);
      rate = 9;
    } else if (this.camMode === 'impact') {
      tx = Math.min(ec.x, Math.max(pc.x, this.impactX));
      rate = 4;
    } else if (this.camMode === 'follow') {
      tx = this.camX;   // hold where the arrow landed until the next turn starts
      ty = pc.y;
      rate = 2;
    }
    const k = 1 - Math.exp(-dt * rate);
    this.camX += (tx - this.camX) * k;
    this.camY += (ty - this.camY) * k;
    this.cam.position.set(this.camX, this.camY - 0.35, d);
    this.cam.lookAt(this.camX, this.camY, 0);
    this.sky.position.set(this.camX, 0, 0);
  }

  // =========================================================================================
  //  helpers
  // =========================================================================================
  private say(msg: string): void {
    this.message = msg;
    this.messageId++;
  }

  private after(t: number, fn: () => void): void {
    this.timers.push({ t, fn });
  }

  private runTimers(dt: number): void {
    if (!this.timers.length) return;
    const due: (() => void)[] = [];
    this.timers = this.timers.filter((tm) => {
      tm.t -= dt;
      if (tm.t <= 0) {
        due.push(tm.fn);
        return false;
      }
      return true;
    });
    for (const fn of due) fn();
  }

  private own<T extends THREE.BufferGeometry | THREE.Material | THREE.Texture>(x: T): T {
    if ((x as THREE.BufferGeometry).isBufferGeometry) this.owned.geometries.push(x as THREE.BufferGeometry);
    else if ((x as THREE.Material).isMaterial) this.owned.materials.push(x as THREE.Material);
    else this.owned.textures.push(x as THREE.Texture);
    return x;
  }

  private makeSky(horizon: THREE.Color): THREE.Mesh {
    const g = this.own(new THREE.SphereGeometry(300, 24, 14));
    const top = new THREE.Color('#3d8fe0'), mid = new THREE.Color('#8cc5f0');
    const pos = g.getAttribute('position');
    const cols = new Float32Array(pos.count * 3);
    const c = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const h = pos.getY(i) / 300;
      if (h > 0.25) c.copy(mid).lerp(top, Math.min(1, (h - 0.25) / 0.6));
      else c.copy(horizon).lerp(mid, Math.max(0, h / 0.25));
      cols.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    const m = new THREE.Mesh(g, this.own(new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false })));
    m.matrixAutoUpdate = true;
    // drawn LAST among opaque objects: only the pixels no tree/mountain/ground covered get shaded
    m.renderOrder = 9;
    m.frustumCulled = false;
    return m;
  }

  /** 9 low-poly clouds of 3-5 puffs each, merged into ONE geometry = one draw call. */
  private makeClouds(): void {
    const mat = this.own(new THREE.MeshLambertMaterial({ color: '#ffffff', flatShading: true, emissive: '#cfe3f2', emissiveIntensity: 0.55 }));
    const rnd = (a: number, b: number, s: number) => a + (b - a) * (0.5 + 0.5 * Math.sin(s * 12.9898) * Math.cos(s * 4.1414));
    const parts: THREE.BufferGeometry[] = [];
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), sc = new THREE.Vector3();
    for (let i = 0; i < 9; i++) {
      const puffs = 3 + (i % 3);
      const cx = -60 + i * 15 + rnd(-4, 4, i), cy = rnd(17, 30, i * 3.3), cz = rnd(-75, -55, i * 1.7);
      for (let j = 0; j < puffs; j++) {
        const r = rnd(1.6, 3.0, i * 7 + j);
        p.set(cx + (j - puffs / 2) * 2.4, cy + rnd(-0.4, 0.6, i + j * 3), cz);
        sc.set(r * 1.3, r * 0.8, r);
        parts.push(new THREE.IcosahedronGeometry(1, 1).applyMatrix4(m.compose(p, q, sc)));
      }
    }
    const merged = this.own(mergeGeometries(parts) ?? new THREE.BufferGeometry());
    for (const g of parts) g.dispose();
    const clouds = new THREE.Mesh(merged, mat);
    clouds.matrixAutoUpdate = false;
    this.root.add(clouds);
  }

  /** Compile every shader the match will need up-front (avoids a hitch on the first shot). */
  warmup(gl: THREE.WebGLRenderer): void {
    const tmp: THREE.Object3D[] = [this.trajPoints, this.debugLines, this.arrows[0].obj, this.arrows[0].trail.mesh];
    const prev = tmp.map((o) => o.visible);
    tmp.forEach((o) => (o.visible = true));
    try {
      gl.compile(this.scene, this.cam);
    } finally {
      tmp.forEach((o, i) => (o.visible = prev[i]));
    }
  }

  private makeDotTexture(): THREE.DataTexture {
    const S = 32;
    const data = new Uint8Array(S * S * 4);
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const d = Math.hypot(x - S / 2 + 0.5, y - S / 2 + 0.5) / (S / 2);
        const a = d < 0.7 ? 255 : d < 1 ? Math.round(255 * (1 - (d - 0.7) / 0.3)) : 0;
        const i = (y * S + x) * 4;
        data[i] = data[i + 1] = data[i + 2] = 255;
        data[i + 3] = a;
      }
    }
    const t = new THREE.DataTexture(data, S, S, THREE.RGBAFormat);
    t.needsUpdate = true;
    t.magFilter = THREE.LinearFilter;
    t.minFilter = THREE.LinearFilter;
    return this.own(t);
  }

  dispose(): void {
    this.timers.length = 0;
    for (const a of this.arrows) {
      this.freeArrow(a);
      a.trail.mesh.geometry.dispose();
    }
    this.player.mixer.stopAllAction();
    this.enemy.mixer.stopAllAction();
    this.player.mixer.uncacheRoot(this.player.mixer.getRoot());
    this.enemy.mixer.uncacheRoot(this.enemy.mixer.getRoot());
    this.particleMesh.dispose();
    for (const g of this.owned.geometries) g.dispose();
    for (const m of this.owned.materials) m.dispose();
    for (const t of this.owned.textures) t.dispose();
    this.scene.remove(this.root);
    this.scene.fog = null;
    this.scene.background = null;
  }
}
