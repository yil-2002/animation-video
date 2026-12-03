// Layer 4: bottom shade, blur-to-sharp white sans captions (key words warm #E5A56B), arch logo and channel name.
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchLogo, ChannelName } from "../hybrid/Brand";
import "../theme"; // loads Inter and Amiri
import { captionStyle, type Cue } from "./captions.ts";
import { C, clamp } from "./engine";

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

export const BasharSubtitles: React.FC<{ cues: Cue[]; channel: string }> = ({ cues, channel }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ms = (frame / fps) * 1000;
  const now = cues.find((c) => ms >= c.fromMs && ms < c.toMs);
  const { lang, ...type } = captionStyle(now?.rtl);
  return (
    <>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(3,10,11,0) 66%, rgba(3,10,11,0.72) 76%, rgba(2,7,8,0.95) 100%)" }} />
      {now ? (
        <div
          lang={lang}
          style={{
            position: "absolute", top: 1421, left: (1080 - 760) / 2, width: 760, display: "flex", flexWrap: "wrap",
            justifyContent: "center", columnGap: 13, textAlign: "center", ...type,
            opacity: Math.min(interpolate(ms, [now.fromMs, now.fromMs + 200], [0, 1], clamp),
              interpolate(ms, [now.toMs - 200, now.toMs], [1, 0], clamp)),
          }}
        >
          {now.words.map((w, i) => {
            const p = interpolate(ms, [w.atMs, w.atMs + 200], [0, 1], clamp);
            return (
              <span key={i} style={{
                color: w.key ? C.warm : "#FFFFFF", opacity: 0.42 + 0.58 * p, filter: `blur(${3.5 * (1 - p)}px)`,
                textShadow: w.key ? "0 0 18px rgba(229,165,107,0.4), 0 4px 16px rgba(0,0,0,0.55)" : "0 4px 16px rgba(0,0,0,0.55)",
              }}>
                {w.text}
              </span>
            );
          })}
        </div>
      ) : null}
      <ArchLogo />
      <ChannelName name={channel} />
    </>
  );
};
