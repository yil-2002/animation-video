// Pure motion maths of the templates (no React): unit-tested in video/tests/ with `node --test`.

// 02_side_walking_fg.png faces LEFT (face, beard and the leading foot point left, his back is to the right).
// It is used as it is - never mirrored (no scaleX(-1)) - so he may only move to the LEFT; moving him to the right
// makes him walk backwards ("moonwalk", pilot v3, 2026-12-02).
export const WALKER_FACING = "left" as const;

// journey_walk: the hero walks from the right part of the frame to the left part (startX > endX, deltaX < 0);
// the place slides slowly the other way (left -> right, bgDeltaX > 0), so the forward walk reads naturally.
export const journeyPath = (p: number): { x: number; bgShift: number } => {
  const t = Math.min(1, Math.max(0, p));
  const dir = WALKER_FACING === "left" ? -1 : 1;
  const [startX, endX] = dir < 0 ? [800, 250] : [250, 800];
  return { x: startX + (endX - startX) * t, bgShift: -26 * dir * (2 * t - 1) };
};

export type VideoShot = { from: number; dur: number; trim: number; zoom: number; origin: string };
export const SHOT_S = 2.7;
export const VEO_CLIP_S = 8;
export const videoShots = (frames: number, fps: number, seed: number): VideoShot[] => {
  const len = Math.round(SHOT_S * fps);
  const n = Math.max(1, Math.round(frames / len));
  const maxStart = Math.max(0, Math.round((VEO_CLIP_S - SHOT_S) * fps));
  return Array.from({ length: n }, (_, j) => {
    const from = Math.round((j * frames) / n);
    const dur = Math.round(((j + 1) * frames) / n) - from;
    return { from, dur, trim: maxStart ? (j * 37 + seed * 53) % (maxStart + 1) : 0, zoom: j % 2 ? 1.16 : 1.0,
             origin: ["50% 45%", "38% 55%", "62% 50%"][(j + seed) % 3] };
  });
};

