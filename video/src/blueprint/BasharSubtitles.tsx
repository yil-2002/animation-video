// Layer 4: bottom shade, two-line karaoke captions (the spoken word bright, key words gold) and the brand frame.
import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { BrandFrame } from "./BrandFrame";
import "../theme"; // loads Inter and Amiri
import { activity, captionStyle, wordStyle, type Cue } from "./captions.ts";
import { clamp } from "./engine";
import { CAPTION } from "./safezone.ts";

export type { Cue } from "./captions.ts";

/** spreads the words of a sentence evenly over its speaking time; *word* marks a key word */
export const cue = (fromMs: number, toMs: number, text: string): Cue => {
  const parts = text.split(" ");
  const step = ((toMs - fromMs) * 0.7) / parts.length;
  return {
    fromMs,
    toMs,
    words: parts.map((p, i) => ({ text: p.replace(/\*/g, ""), atMs: fromMs + 150 + i * step, key: p.includes("*") })),
  };
};

export const BasharSubtitles: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ms = (frame / fps) * 1000;
  const now = cues.find((c) => ms >= c.fromMs && ms < c.toMs);
  const { lang, ...type } = useMemo(() => captionStyle(now?.rtl), [now?.rtl]);
  return (
    <>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(3,10,11,0) 66%, rgba(3,10,11,0.72) 73%, rgba(2,7,8,0.95) 100%)" }} />
      <BrandFrame />
      {now ? (
        <div
          style={{
            position: "absolute", top: CAPTION.top, height: CAPTION.height, left: (1080 - CAPTION.width) / 2,
            width: CAPTION.width, display: "flex", alignItems: "center", justifyContent: "center",
            // a reel's first card is there on frame 0
            opacity: Math.min(now.fromMs === 0 ? 1 : interpolate(ms, [now.fromMs, now.fromMs + 100], [0, 1], clamp),
              interpolate(ms, [now.toMs - 100, now.toMs], [1, 0], clamp)),
          }}
        >
          <div lang={lang} style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 13, textAlign: "center", ...type }}>
            {now.words.map((w, i) => (
              <span key={i} style={{ ...wordStyle(activity(now, i, ms), w.key), textShadow: "0 4px 16px rgba(0,0,0,0.6)" }}>
                {w.text}
              </span>
            ))}
          </div>
        </div>
      ) : null}
    </>
  );
};
