/** Single source of truth for video and audio timing (also imported by the Node CLI). */
export const FPS = 60;
export const WIDTH = 1080;
export const HEIGHT = 1920;
export const INTRO_SEC = 1;
export const TAIL_SEC = 1.65;
export const THEMES = ["rainy_night", "fajr_dawn", "starry_night", "warm_mihrab"] as const;
export type Theme = (typeof THEMES)[number];

export type Timeline = { tickFrames: number[]; durationInFrames: number };

export const timeline = (count: number, tempo: number): Timeline => {
  if (!Number.isInteger(count) || count < 1 || count > 1000) throw new Error("count: butun son, 1..1000");
  if (!(tempo >= 0.4 && tempo <= 10)) throw new Error("tempo: 0.4..10 soniya");
  // Ticks sit exactly on frames, so the sound (frame / FPS) cannot drift from the picture.
  const tickFrames = Array.from({ length: count }, (_, i) => Math.round((INTRO_SEC + i * tempo) * FPS));
  return { tickFrames, durationInFrames: Math.round((INTRO_SEC + count * tempo + TAIL_SEC) * FPS) };
};

/** Number of beads counted at `frame`. */
export const countAt = (tickFrames: number[], frame: number): number => {
  let n = 0;
  while (n < tickFrames.length && tickFrames[n]! <= frame) n++;
  return n;
};

/**
 * Strand position in bead steps: -1 before the first tick, i exactly at tick i. Each step accelerates
 * into the stop and lands on the tick frame, then rebounds with a small damped spring.
 */
export const strandAt = (tickFrames: number[], frame: number): number => {
  const done = countAt(tickFrames, frame);
  const next = tickFrames[done];
  const last = tickFrames[done - 1];
  let position = done - 1;
  if (next !== undefined) {
    const gap = last === undefined ? FPS : next - last;
    const travel = Math.min(0.34 * FPS, gap * 0.6);
    const u = (frame - (next - travel)) / travel;
    if (u > 0) position += u * u * (2 - u);
  }
  if (last !== undefined) {
    const t = (frame - last) / FPS;
    position += 0.07 * Math.exp(-11 * t) * Math.sin(27 * t);
  }
  return position;
};
