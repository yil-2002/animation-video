// Pure motion maths of the templates (no React): unit-tested in video/tests/ with `node --test`.

// 02_side_walking_fg.png faces RIGHT: he may only move to the right, or he walks backwards ("moonwalk").
export const WALKER_FACING = "right" as const;

// journey_walk: the hero walks from the left part of the frame to the right part (deltaX > 0, never flipped);
// the place slides slowly the other way (right -> left), so the forward walk reads naturally.
export const journeyPath = (p: number): { x: number; bgShift: number } => {
  const t = Math.min(1, Math.max(0, p));
  const [startX, endX] = WALKER_FACING === "right" ? [250, 800] : [800, 250];
  return { x: startX + (endX - startX) * t, bgShift: 26 - 52 * t };
};
