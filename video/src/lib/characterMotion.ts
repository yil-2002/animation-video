// Micro-motion for faceless figures, so nobody stands frozen: breathing, a turning head, a hand gesture.
// Pure functions of the local frame (frame-deterministic). Angles are degrees, offsets are pixels.

const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

/** soft start and soft stop (smootherstep), 0..1 */
export const easeSoft = (t: number): number => {
  const x = clamp01(t);
  return x * x * x * (x * (x * 6 - 15) + 10);
};

/** chest rise: `lift` moves the upper body, `scaleY` swells it about the feet; give each figure its own `seed` */
export const breathe = (frame: number, seed = 0, period = 84, amp = 4): { lift: number; scaleY: number } => {
  const wave = Math.sin((2 * Math.PI * frame) / period + seed * 1.9);
  return { lift: -amp * wave, scaleY: 1 + 0.006 * wave * (amp / 4) };
};

/** a head turn through keys [frame, turn -1..1] (rising frames), eased, with a slight idle drift on top */
export const headTurn = (frame: number, keys: [number, number][], seed = 0): { turn: number; x: number; rotate: number } => {
  let turn = keys[0]?.[1] ?? 0;
  for (let i = 1; i < keys.length; i++) {
    const [a, from] = keys[i - 1];
    const [b, to] = keys[i];
    if (frame > a) turn = from + (to - from) * easeSoft((frame - a) / Math.max(1, b - a));
  }
  turn += 0.06 * Math.sin((2 * Math.PI * frame) / 130 + seed * 2.7);
  return { turn, x: 12 * turn, rotate: 8 * turn };
};

/** 0..1 raise of a hand from `start`: a small dip before it, the rise, a hold with a living tremor, then down */
export const gesture = (frame: number, start: number, { rise = 14, hold = 30, fall = 18 } = {}): number => {
  const t = frame - start;
  const dip = t > -6 && t < 0 ? -0.08 * Math.sin((Math.PI * (t + 6)) / 6) : 0;
  const up = easeSoft(t / rise);
  const down = 1 - easeSoft((t - rise - hold) / fall);
  const alive = up === 1 && down === 1 ? 0.025 * Math.sin((t - rise) / 5) * Math.sin((Math.PI * (t - rise)) / hold) : 0;
  return dip + up * down + alive;
};
