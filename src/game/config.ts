/** Tunable prototype values for the archery duel. Units: metres, seconds, m/s. */
export const CONFIG = {
  gravity: 9.81,
  archerX: 9, // player at -9, enemy at +9 (18 m apart)
  minSpeed: 6,
  maxSpeed: 26,
  minAngleDeg: -15,
  maxAngleDeg: 85,
  arrowLength: 0.78,
  maxHp: 100,
  damage: { head: 100, body: 50, limb: 25 },
  physicsStep: 1 / 120, // fixed sub-step for projectile integration + collision
  dragForFullPower: 0.38, // fraction of the screen's SHORT side the finger must pull for 100 % power
  minPowerToShoot: 0.08,
  trajectoryPreviewSeconds: 0.85,
  enemyThinkSeconds: 0.8,
  enemyDrawSeconds: 0.75,
  enemyHoldSeconds: 0.45,
  turnPauseSeconds: 1.0,
  groundY: 0,
  worldHalfWidth: 46,
} as const;

export type Zone = 'head' | 'body' | 'limb';

export const DIFFICULTY = {
  easy: { label: 'Easy', angleErrDeg: 8, speedErr: 0.1, learn: 0.9, minAngleErrDeg: 2.5, minSpeedErr: 0.035, headshotChance: 0 },
  normal: { label: 'Normal', angleErrDeg: 4.6, speedErr: 0.065, learn: 0.85, minAngleErrDeg: 1.2, minSpeedErr: 0.02, headshotChance: 0.12 },
  hard: { label: 'Hard', angleErrDeg: 1.7, speedErr: 0.025, learn: 0.8, minAngleErrDeg: 0.5, minSpeedErr: 0.01, headshotChance: 0.3 },
} as const;

export type Difficulty = keyof typeof DIFFICULTY;
export const DIFFICULTIES: Difficulty[] = ['easy', 'normal', 'hard'];

export function damageFor(zone: Zone): number {
  return CONFIG.damage[zone];
}

export function speedForPower(power01: number, scale = 1): number {
  const p = Math.min(1, Math.max(0, power01));
  return (CONFIG.minSpeed + p * (CONFIG.maxSpeed - CONFIG.minSpeed)) * scale;
}
