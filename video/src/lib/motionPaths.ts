// Shared path motion on @remotion/paths: a line that draws itself and one shape morphing into the next.
// Pure and frame-deterministic. One path = one subpath, and give both outlines of a morph the same direction.
import { evolvePath, getLength, getPointAtLength, getTangentAtLength, interpolatePath } from "@remotion/paths";

const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

// getLength parses the whole path; a scene asks for the same few paths on every frame
const lengths = new Map<string, number>();
export const pathLength = (d: string): number => {
  let n = lengths.get(d);
  if (n === undefined) {
    if (lengths.size > 500) lengths.clear(); // morphing outlines are new strings on every frame
    lengths.set(d, (n = getLength(d)));
  }
  return n;
};

/** the stroke props that show the first `progress` (0..1) of the line: evolvePath() with the length cached */
export const drawStroke = (d: string, progress: number): ReturnType<typeof evolvePath> => {
  const p = clamp01(progress);
  const length = pathLength(d);
  // at 0 evolvePath hides the line with a longer dash (a browser rounding artefact)
  return p === 0
    ? { strokeDasharray: `${length * 1.5} ${length * 1.5}`, strokeDashoffset: length * 1.5 }
    : { strokeDasharray: `${length} ${length}`, strokeDashoffset: length - p * length };
};

/** the point and direction (degrees) `progress` (0..1) along the line: a pen tip, a traveller */
export const along = (d: string, progress: number): { x: number; y: number; angle: number } => {
  const at = clamp01(progress) * pathLength(d);
  const point = getPointAtLength(d, at) ?? { x: 0, y: 0 }; // null only for an empty path
  const t = getTangentAtLength(d, at) ?? { x: 1, y: 0 };
  return { x: point.x, y: point.y, angle: (Math.atan2(t.y, t.x) * 180) / Math.PI };
};

/** only the point (the glowing pen tip): along() without the tangent */
export const pointAt = (d: string, progress: number): { x: number; y: number } | null =>
  getPointAtLength(d, clamp01(progress) * pathLength(d));

/** interpolatePath(), clamped: `from` at 0, `to` at 1 */
export const morph = (from: string, to: string, progress: number): string => {
  const p = clamp01(progress);
  return p === 0 ? from : p === 1 ? to : interpolatePath(p, from, to);
};

/** a chain of shapes: `step` 0 is the first, 1.5 is halfway from the second to the third */
export const morphChain = (shapes: string[], step: number): string => {
  const s = Math.min(shapes.length - 1, Math.max(0, step));
  const i = Math.min(shapes.length - 2, Math.floor(s));
  return i < 0 ? shapes[0] : morph(shapes[i], shapes[i + 1], s - i);
};

/** Scene hand-over instead of a hard swap: a scene opens on the previous scene's outline and turns it into its own. */
export const handover = (previous: string, next: string, frame: number, frames = 14): string => {
  const t = clamp01(frame / frames);
  return morph(previous, next, t * t * (3 - 2 * t));
};
