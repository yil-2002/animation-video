// The speaker's words grouped like the production captions (<= 2 lines, Arabic in its own RTL block), measured once
// the fonts are in.
import { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";
import { toBlocks } from "../hybrid/Subtitles";
import { fontsReady } from "../theme";
import { cuesOf, type Cue } from "./captions.ts";
import type { Word } from "./storyboard.ts";

export const useCues = ({ words, durationS }: { words: Word[]; durationS: number }): Cue[] => {
  const [cues, setCues] = useState<Cue[]>([]);
  const [handle] = useState(() => delayRender("caption fonts"));
  useEffect(() => {
    fontsReady.then(() => {
      const spoken = words.map((w) => ({ ...w, highlight: !!w.highlight }));
      setCues(cuesOf(toBlocks(spoken, null, Math.round(durationS * 1000)), spoken));
      continueRender(handle);
    });
  }, [handle, words, durationS]);
  return cues;
};
