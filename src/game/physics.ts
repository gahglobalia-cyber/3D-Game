/**
 * Projectile physics + 2D collision helpers (pure functions, no three.js -> unit-testable).
 * The battle plays in the X/Y plane (X = across the field, Y = up).
 *
 *   vx = power * cos(angle) * facing      vy = power * sin(angle)
 *   each step:  vy -= g * dt ;  x += vx * dt ;  y += vy * dt      (semi-implicit Euler)
 */
export type Projectile = { x: number; y: number; vx: number; vy: number };

export function launch(x: number, y: number, speed: number, angleRad: number, facing: 1 | -1): Projectile {
  return { x, y, vx: speed * Math.cos(angleRad) * facing, vy: speed * Math.sin(angleRad) };
}

export function stepProjectile(p: Projectile, gravity: number, dt: number): void {
  p.vy -= gravity * dt;
  p.x += p.vx * dt;
  p.y += p.vy * dt;
}

/** Fill `out` with [x0,y0,x1,y1,...] points of the predicted path. Returns the number of points. */
export function sampleTrajectory(
  x0: number, y0: number, vx: number, vy: number, gravity: number,
  dt: number, maxTime: number, groundY: number, out: Float32Array,
): number {
  const max = Math.floor(out.length / 2);
  let x = x0, y = y0, v = vy, n = 0, t = 0;
  while (n < max && t <= maxTime) {
    out[n * 2] = x;
    out[n * 2 + 1] = y;
    n++;
    v -= gravity * dt;
    x += vx * dt;
    y += v * dt;
    t += dt;
    if (y < groundY) break;
  }
  return n;
}

/** Result of closestSegSeg2D: squared distance and parameters (0..1) on each segment. */
export type SegResult = { dist2: number; s: number; t: number };

/** Closest points between segments P1Q1 and P2Q2 (2D). Writes into `out` (no allocation). */
export function closestSegSeg2D(
  p1x: number, p1y: number, q1x: number, q1y: number,
  p2x: number, p2y: number, q2x: number, q2y: number, out: SegResult,
): SegResult {
  const d1x = q1x - p1x, d1y = q1y - p1y, d2x = q2x - p2x, d2y = q2y - p2y;
  const rx = p1x - p2x, ry = p1y - p2y;
  const a = d1x * d1x + d1y * d1y, e = d2x * d2x + d2y * d2y, f = d2x * rx + d2y * ry;
  let s = 0, t = 0;
  const EPS = 1e-9;
  if (a <= EPS && e <= EPS) {
    s = 0; t = 0;
  } else if (a <= EPS) {
    s = 0; t = clamp01(f / e);
  } else {
    const c = d1x * rx + d1y * ry;
    if (e <= EPS) {
      t = 0; s = clamp01(-c / a);
    } else {
      const b = d1x * d2x + d1y * d2y;
      const denom = a * e - b * b;
      s = denom > EPS ? clamp01((b * f - c * e) / denom) : 0;
      t = (b * s + f) / e;
      if (t < 0) { t = 0; s = clamp01(-c / a); } else if (t > 1) { t = 1; s = clamp01((b - c) / a); }
    }
  }
  const cx = p1x + d1x * s - (p2x + d2x * t);
  const cy = p1y + d1y * s - (p2y + d2y * t);
  out.dist2 = cx * cx + cy * cy;
  out.s = s;
  out.t = t;
  return out;
}

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

/** Angle of travel (radians) for a velocity vector. */
export function headingOf(vx: number, vy: number): number {
  return Math.atan2(vy, vx);
}
