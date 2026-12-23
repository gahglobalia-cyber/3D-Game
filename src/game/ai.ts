/**
 * Enemy archer AI: solve the ballistic angle for a chosen speed, then add aiming error.
 * The error shrinks with difficulty and after every miss ("learning"), so the enemy zeroes in.
 */
import { CONFIG, DIFFICULTY, type Difficulty } from './config.ts';

/** Minimum launch speed that can reach a target dx away (dx > 0) and dy higher. */
export function minLaunchSpeed(dx: number, dy: number, g: number): number {
  return Math.sqrt(g * (dy + Math.sqrt(dx * dx + dy * dy)));
}

/** Low-arc launch angle (radians) to hit (dx, dy) at speed v, or null if out of range. */
export function solveLowArc(dx: number, dy: number, v: number, g: number): number | null {
  const v2 = v * v;
  const disc = v2 * v2 - g * (g * dx * dx + 2 * dy * v2);
  if (disc < 0) return null;
  return Math.atan2(v2 - Math.sqrt(disc), g * dx);
}

export type Rng = () => number;

export function gaussian(rng: Rng): number {
  let u = 0, v = 0;
  while (u === 0) u = rng();
  while (v === 0) v = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

export type ShotPlan = { angle: number; speed: number; target: 'head' | 'body'; idealAngle: number };

export class EnemyBrain {
  /** 1 = full base error; multiplied by `learn` after each miss, reset on a new match. */
  errorScale = 1;
  difficulty: Difficulty;
  /** extra multiplier from the level number (later levels aim better) */
  levelScale = 1;
  private rng: Rng;
  constructor(difficulty: Difficulty, rng: Rng = Math.random) {
    this.difficulty = difficulty;
    this.rng = rng;
  }

  reset(difficulty?: Difficulty): void {
    if (difficulty) this.difficulty = difficulty;
    this.errorScale = 1;
  }

  /** dx = horizontal distance to the target (positive), dy = target height minus launch height. */
  plan(dx: number, dyBody: number, dyHead: number, gravity: number): ShotPlan {
    const d = DIFFICULTY[this.difficulty];
    const target = this.rng() < d.headshotChance ? 'head' : 'body';
    const dy = target === 'head' ? dyHead : dyBody;
    const vmin = minLaunchSpeed(dx, dy, gravity);
    const speed = Math.min(CONFIG.maxSpeed, Math.max(CONFIG.minSpeed, vmin * (1.1 + this.rng() * 0.25)));
    const ideal = solveLowArc(dx, dy, speed, gravity) ?? Math.PI / 4;
    const k = this.errorScale * this.levelScale;
    const angErr = Math.max(d.minAngleErrDeg, d.angleErrDeg * k) * (Math.PI / 180);
    const spdErr = Math.max(d.minSpeedErr, d.speedErr * k);
    const angle = ideal + gaussian(this.rng) * angErr;
    const noisySpeed = speed * (1 + gaussian(this.rng) * spdErr);
    return { angle, speed: noisySpeed, target, idealAngle: ideal };
  }

  /** Call after the enemy's arrow lands. */
  observe(hit: boolean): void {
    if (!hit) this.errorScale *= DIFFICULTY[this.difficulty].learn;
  }
}
