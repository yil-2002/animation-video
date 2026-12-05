// Caption cues of the blueprint reel. Blocks come from the production captions (hybrid/Subtitles toBlocks), which
// give Arabic its own block; such a block is set right to left in Amiri and carries no key-word colour.
import type { Block } from "../hybrid/Subtitles";
import type { Word } from "./storyboard.ts";

export type CueWord = { text: string; atMs: number; key?: boolean };
export type Cue = { fromMs: number; toMs: number; words: CueWord[]; rtl?: boolean };

export const cuesOf = (blocks: Block[], spoken: Word[]): Cue[] =>
  blocks.map((b) => ({
    fromMs: b.showMs,
    toMs: b.hideMs,
    rtl: b.rtl,
    words: b.words.map((w) => ({
      text: w.text,
      atMs: w.startMs,
      key: !b.rtl && spoken.some((x) => x.highlight && x.startMs === w.startMs),
    })),
  }));

// Karaoke: only the word being spoken is bright and sharp; it holds until the next word starts.
export const GOLD = "#E09F3E";
const SWITCH_MS = 90;

/** 0..1: how much word `i` of the cue is the one being spoken at `ms` (the first word is lit from the cue's start) */
export const activity = (cue: Cue, i: number, ms: number): number => {
  const ramp = (at: number): number => Math.min(1, Math.max(0, (ms - at) / SWITCH_MS));
  const on = i === 0 ? 1 : ramp(cue.words[i].atMs);
  const next = cue.words[i + 1];
  return next ? on * (1 - ramp(next.atMs)) : on;
};

export const wordStyle = (p: number, key?: boolean) => ({
  color: key && p >= 0.5 ? GOLD : "#FFFFFF",
  opacity: 0.46 + 0.54 * p,
  filter: p < 0.99 ? `blur(${(1.8 * (1 - p)).toFixed(2)}px)` : undefined,
});

/** typography and direction of a caption block; the family names are the ones theme.ts loads */
export const captionStyle = (rtl?: boolean) =>
  rtl
    ? { direction: "rtl" as const, lang: "ar", fontFamily: "Amiri", fontWeight: 700, fontSize: 56, lineHeight: 1.5 }
    : { direction: "ltr" as const, lang: "uz", fontFamily: "Inter", fontWeight: 800, fontSize: 48, lineHeight: 1.24 };
