// Visual rhythm of every story reel: the camera glides (push and pan, never a jump) towards a new framing at least
// every 3.5 s, arriving on a spoken word where one falls in time. Pure and frame-deterministic.
export const MAX_HOLD_S = 3.5;
const MIN_HOLD_S = 2.5;
export type Shot = { scale: number; x: number; y: number };
// |x| <= 540 * (scale - 1) and |y| <= 960 * (scale - 1): the picture's edge never shows
export const SHOTS: Shot[] = [
  { scale: 1.01, x: 0, y: 0 },
  { scale: 1.07, x: 0, y: -22 },
  { scale: 1.035, x: -16, y: 0 },
  { scale: 1.065, x: 22, y: 14 },
];

/** frames on which a new framing starts: every scene start, plus cuts inside any scene longer than MAX_HOLD_S */
export const beatFrames = (sceneStarts: number[], total: number, wordStarts: number[], fps: number): number[] => {
  const max = Math.floor(MAX_HOLD_S * fps);
  const out: number[] = [];
  sceneStarts.forEach((a, s) => {
    const b = sceneStarts[s + 1] ?? total;
    const n = Math.max(1, Math.ceil((b - a) / max));
    let prev = a;
    out.push(a);
    for (let i = 1; i < n; i++) {
      const ideal = Math.round(a + (i * (b - a)) / n);
      const lo = Math.max(b - (n - i) * max, prev + Math.min(Math.round(MIN_HOLD_S * fps), Math.floor((b - a) / n)));
      const hi = prev + max;
      const near = wordStarts
        .filter((w) => w >= lo && w <= hi)
        .sort((p, q) => Math.abs(p - ideal) - Math.abs(q - ideal))[0];
      prev = near ?? ideal;
      out.push(prev);
    }
  });
  return out;
};

const mix = (a: Shot, b: Shot, p: number): Shot => ({
  scale: a.scale + (b.scale - a.scale) * p,
  x: a.x + (b.x - a.x) * p,
  y: a.y + (b.y - a.y) * p,
});

export const cameraAt = (frame: number, beats: number[], total: number): Shot => {
  let i = 0;
  while (i + 1 < beats.length && beats[i + 1] <= frame) i++;
  const end = beats[i + 1] ?? total;
  const t = Math.min(1, Math.max(0, (frame - beats[i]) / Math.max(1, end - beats[i])));
  // eased, but never at rest: half linear, half smoothstep (the reel's first frame is already moving)
  return mix(SHOTS[i % SHOTS.length], SHOTS[(i + 1) % SHOTS.length], 0.5 * t + 0.5 * t * t * (3 - 2 * t));
};
