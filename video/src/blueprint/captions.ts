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

/** typography and direction of a caption block; the family names are the ones theme.ts loads */
export const captionStyle = (rtl?: boolean) =>
  rtl
    ? { direction: "rtl" as const, lang: "ar", fontFamily: "Amiri", fontWeight: 700, fontSize: 56, lineHeight: 1.5 }
    : { direction: "ltr" as const, lang: "uz", fontFamily: "Inter", fontWeight: 800, fontSize: 48, lineHeight: 1.24 };
