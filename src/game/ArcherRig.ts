/**
 * One archer (Chai Commander or his rival) on the battlefield: the skinned GLB, its
 * AnimationMixer, aim bending and hitboxes.
 *
 * Placement: models face +Z in glTF. The player stands at x=-9 turned to face +X; the enemy at
 * x=+9 faces -X and is mirrored (scale.x = -1) so BOTH show their right side to the camera.
 * Aim: after the mixer runs we add a rotation to the spine (and a partial counter-rotation to the
 * neck) about the character's own side-to-side axis, so the bow arm tilts to the chosen angle
 * while the legs stay planted. Everything is skeletal - the model itself never rotates.
 */
import * as THREE from 'three';
import type { Zone } from './config.ts';

/** The 22 baked clips of chai_commander.glb (same names in the 2D sprite set). */
export const ARCHER_CLIPS = [
  'idle', 'walk', 'run', 'turn_left', 'turn_right', 'look_around',
  'greeting', 'talking', 'laughing', 'happy', 'sad', 'angry', 'surprised',
  'hold_bow', 'pull_string', 'aim_bow', 'release_arrow', 'hit_reaction', 'stagger', 'fall_down', 'victory', 'defeat',
] as const;
export type ArcherAnim = (typeof ARCHER_CLIPS)[number];

/** Clips that play once and hold their last frame; every other clip loops seamlessly. */
export const ONE_SHOT: ReadonlySet<string> = new Set(['turn_left', 'turn_right', 'surprised', 'pull_string',
  'release_arrow', 'hit_reaction', 'stagger', 'fall_down', 'victory', 'defeat']);

export type Capsule = { ax: number; ay: number; bx: number; by: number; r: number; zone: Zone; bone: THREE.Object3D };

const BONES = ['hips', 'spine', 'neck', 'head', 'upper_arm_L', 'forearm_L', 'hand_L', 'upper_arm_R', 'forearm_R',
  'hand_R', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R', 'arrow'] as const;
type BoneName = (typeof BONES)[number];

const _m = new THREE.Matrix4();
const _mi = new THREE.Matrix4();
const _p = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _dq = new THREE.Quaternion();
const _s = new THREE.Vector3();
const _axis = new THREE.Vector3();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();

export class ArcherRig {
  readonly holder = new THREE.Group();
  readonly mixer: THREE.AnimationMixer;
  readonly bones = {} as Record<BoneName, THREE.Object3D>;
  readonly capsules: Capsule[] = [];
  readonly facing: 1 | -1;
  private actions: Record<string, THREE.AnimationAction> = {};
  private current: THREE.AnimationAction | null = null;
  currentName = '';
  private nocked: THREE.Object3D | null = null;
  private onFinished: (() => void) | null = null;
  /** aim pitch (radians) of the arrow in the un-bent aim_bow pose, measured at load */
  basePitch = 0;
  bend = 0;          // current applied bend (radians, + = aim higher)
  bendTarget = 0;
  bendWeight = 0;    // 0 = no bend (idle, hit...), 1 = full bend (drawing, aiming)
  bendWeightTarget = 0;
  /** spine/neck rotation as the animation left them (before our aim bend). glTF drops constant
   *  tracks, so the mixer does not rewrite these every frame; we restore them ourselves. */
  private spineBase = new THREE.Quaternion();
  private neckBase = new THREE.Quaternion();

  private model: THREE.Object3D;

  constructor(model: THREE.Object3D, clips: THREE.AnimationClip[], x: number, facing: 1 | -1) {
    this.model = model;
    this.facing = facing;
    this.holder.add(model);
    this.holder.position.set(x, 0, 0);
    this.holder.rotation.y = facing * Math.PI / 2;
    if (facing < 0) this.holder.scale.x = -1;   // mirror so the right side faces the camera
    model.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) o.frustumCulled = false;
      if (o.name === 'NockedArrow') this.nocked = o;
      if ((BONES as readonly string[]).includes(o.name) && (o as THREE.Bone).isBone) this.bones[o.name as BoneName] = o;
    });
    for (const n of BONES) if (!this.bones[n]) throw new Error(`archer bone missing: ${n}`);
    this.spineBase.copy(this.bones.spine.quaternion);
    this.neckBase.copy(this.bones.neck.quaternion);
    this.mixer = new THREE.AnimationMixer(model);
    for (const c of clips) this.actions[c.name] = this.mixer.clipAction(c);
    this.mixer.addEventListener('finished', (e) => {
      if ((e as unknown as { action: THREE.AnimationAction }).action === this.current && this.onFinished) {
        const cb = this.onFinished;
        this.onFinished = null;
        cb();
      }
    });
    this.measureBasePitch();
    for (let i = 0; i < 10; i++) {
      this.capsules.push({ ax: 0, ay: 0, bx: 0, by: 0, r: 0, zone: 'limb', bone: this.bones.hips });
    }
    this.play('idle', 0);
  }

  get clipNames(): string[] {
    return Object.keys(this.actions);
  }

  private measureBasePitch(): void {
    const a = this.actions.aim_bow;
    if (!a) return;
    a.reset().play();
    this.mixer.update(0);
    this.holder.updateMatrixWorld(true);
    const d = this.arrowDirModel(_a);
    this.basePitch = Math.atan2(d.y, d.z);
    a.stop();
  }

  /** arrow bone +Y (nock -> tip) expressed in the model's own space (+Z = forward) */
  private arrowDirModel(out: THREE.Vector3): THREE.Vector3 {
    _mi.copy(this.model.matrixWorld).invert();
    _m.multiplyMatrices(_mi, this.bones.arrow.matrixWorld);
    _m.decompose(_p, _q, _s);
    return out.set(0, 1, 0).applyQuaternion(_q).normalize();
  }

  play(name: ArcherAnim, fade = 0.18, opts: { onDone?: () => void; timeScale?: number } = {}): void {
    const next = this.actions[name];
    if (!next) return;
    const prev = this.current;
    next.enabled = true;
    next.paused = false;
    next.timeScale = opts.timeScale ?? 1;
    next.setEffectiveWeight(1);
    if (ONE_SHOT.has(name)) {
      next.setLoop(THREE.LoopOnce, 1);
      next.clampWhenFinished = true;
    } else {
      next.setLoop(THREE.LoopRepeat, Infinity);
    }
    if (prev !== next) {
      next.reset();
      next.play();
      if (prev && fade > 0) prev.crossFadeTo(next, fade, false);
      else if (prev) prev.stop();
    } else if (ONE_SHOT.has(name)) {
      next.reset().play();
    }
    this.current = next;
    this.currentName = name;
    this.onFinished = opts.onDone ?? null;
  }

  /** Hold pull_string at a fraction of its length (finger drag = string draw). */
  scrubDraw(t01: number): void {
    if (this.currentName !== 'pull_string') this.play('pull_string', 0.12);
    const a = this.current!;
    const d = a.getClip().duration;
    a.paused = true;
    a.time = Math.min(d - 1e-3, Math.max(0, t01) * d);
  }

  setNockedVisible(v: boolean): void {
    if (this.nocked) this.nocked.visible = v;
  }

  /** Aim the bow at `angle` (radians above horizontal, toward the opponent). */
  aimAt(angle: number): void {
    this.bendTarget = angle - this.basePitch;
    this.bendWeightTarget = 1;
  }

  relax(): void {
    this.bendWeightTarget = 0;
  }

  update(dt: number): void {
    const spine = this.bones.spine, neck = this.bones.neck;
    spine.quaternion.copy(this.spineBase);
    neck.quaternion.copy(this.neckBase);
    this.mixer.update(dt);
    this.spineBase.copy(spine.quaternion);
    this.neckBase.copy(neck.quaternion);
    const k = 1 - Math.exp(-dt * 14);
    this.bend += (this.bendTarget - this.bend) * k;
    this.bendWeight += (this.bendWeightTarget - this.bendWeight) * (1 - Math.exp(-dt * 8));
    const b = this.bend * this.bendWeight;
    this.holder.updateMatrixWorld(true);
    if (Math.abs(b) > 1e-4) {
      // rotation about model +X by -b tilts the forward (+Z) direction upward by b
      this.rotateAboutModelX(this.bones.spine, -b);
      this.rotateAboutModelX(this.bones.neck, b * 0.55);   // keep the head from tipping too far
      this.holder.updateMatrixWorld(true);
    }
    this.updateCapsules();
  }

  private rotateAboutModelX(bone: THREE.Object3D, angle: number): void {
    const parent = bone.parent!;
    parent.updateWorldMatrix(true, false);
    _mi.copy(this.model.matrixWorld).invert();
    _m.multiplyMatrices(_mi, parent.matrixWorld);
    _m.decompose(_p, _q, _s);
    _axis.set(1, 0, 0).applyQuaternion(_q.invert()).normalize();
    _dq.setFromAxisAngle(_axis, angle);
    bone.quaternion.premultiply(_dq);
    bone.updateMatrix();
  }

  /** World position of the nock (arrow bone origin). */
  nockWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.bones.arrow.getWorldPosition(out);
  }

  private point(bone: BoneName, y: number, out: THREE.Vector3): THREE.Vector3 {
    return out.set(0, y, 0).applyMatrix4(this.bones[bone].matrixWorld);
  }

  private setCap(i: number, a: THREE.Vector3, b: THREE.Vector3, r: number, zone: Zone, bone: BoneName): void {
    const c = this.capsules[i];
    c.ax = a.x; c.ay = a.y; c.bx = b.x; c.by = b.y; c.r = r; c.zone = zone; c.bone = this.bones[bone];
  }

  private updateCapsules(): void {
    // Cartoon proportions (both archers, 1.92 m): the big head + hair + beard fit a sphere of
    // r 0.22 whose centre is 0.21 m up the head bone; the torso is ~0.34 m deep seen from the side.
    this.point('head', 0.21, _a);
    this.setCap(0, _a, _a, 0.22, 'head', 'head');
    this.point('hips', -0.02, _a);
    this.point('neck', 0.02, _b);
    this.setCap(1, _a, _b, 0.17, 'body', 'spine');
    let i = 2;
    for (const s of ['L', 'R'] as const) {
      this.point(`upper_arm_${s}`, 0, _a);
      this.point(`forearm_${s}`, 0, _b);
      this.setCap(i++, _a, _b, 0.075, 'limb', `upper_arm_${s}`);
      this.point(`hand_${s}`, 0.09, _a);                 // slim forearm down to the fist
      this.setCap(i++, _b, _a, 0.065, 'limb', `forearm_${s}`);
      this.point(`thigh_${s}`, 0, _a);
      this.point(`shin_${s}`, 0, _b);
      this.setCap(i++, _a, _b, 0.095, 'limb', `thigh_${s}`);
      this.point(`foot_${s}`, 0, _a);
      this.setCap(i++, _b, _a, 0.078, 'limb', `shin_${s}`);
    }
  }

  /** Height of the head / chest centre in world space (used by the enemy AI). */
  targetPoints(): { head: { x: number; y: number }; body: { x: number; y: number } } {
    const h = this.capsules[0], b = this.capsules[1];
    return { head: { x: h.ax, y: h.ay }, body: { x: (b.ax + b.bx) / 2, y: b.ay * 0.35 + b.by * 0.65 } };
  }

  /** Reset to the idle stance at match start. */
  reset(): void {
    this.mixer.stopAllAction();   // restores the bind pose of every animated property
    this.spineBase.copy(this.bones.spine.quaternion);
    this.neckBase.copy(this.bones.neck.quaternion);
    this.current = null;
    this.currentName = '';
    this.onFinished = null;
    this.bend = this.bendTarget = this.bendWeight = this.bendWeightTarget = 0;
    this.setNockedVisible(true);
    this.play('idle', 0);
    this.update(0);
  }
}
