// Timing of a studio reel: reel.json holds the approved words and where each scene starts; frames are computed here.
import type { Word } from "../blueprint/storyboard.ts";

export const FPS = 30;
export const FADE = 10;

export type ReelData = {
  slug: string;
  durationS: number;
  channel: string;
  voice: string; // path under video/public; "" = silent
  voiceLufs?: number;
  words: Word[];
  scenes: { startWord: number }[]; // one per SceneNN.tsx, in order; the first starts at frame 0
};

export type SceneSpan = { from: number; frames: number; words: [number, number] };

export const totalFrames = (r: ReelData): number => Math.ceil(r.durationS * FPS) + 1;

export const spans = (r: ReelData): SceneSpan[] => {
  if (!r.scenes.length) throw new Error(`reel "${r.slug}" has no scenes`);
  const starts = r.scenes.map((s, i) => {
    const w = r.words[s.startWord];
    if (!w) throw new Error(`scene ${i + 1}: word ${s.startWord} is outside the transcript`);
    return i === 0 ? 0 : Math.round((w.startMs / 1000) * FPS);
  });
  return starts.map((from, i) => {
    const end = i + 1 < starts.length ? starts[i + 1] : totalFrames(r);
    if (end - from <= FADE) throw new Error(`scene ${i + 1} is too short (${end - from} frames)`);
    const next = i + 1 < r.scenes.length ? r.scenes[i + 1].startWord : r.words.length;
    return { from, frames: end - from, words: [i === 0 ? 0 : r.scenes[i].startWord, next - 1] };
  });
};

/** local frame on which word `index` starts to be spoken */
export const wordFrame = (r: ReelData, span: SceneSpan, index: number): number => {
  const w = r.words[index];
  if (!w) throw new Error(`word ${index} is outside the transcript`);
  return Math.max(0, Math.round((w.startMs / 1000) * FPS) - span.from);
};
