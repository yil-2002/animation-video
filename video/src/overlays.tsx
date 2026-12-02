import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { sans, theme } from "./theme";

// Overlays kept from the v7 reel (they tested well): the 0-3 s hook title and the send/save nudge at the end.
const TITLE_SHADOW = "0 4px 16px rgba(10,20,16,0.75), 0 0 4px rgba(10,20,16,0.9)";
const TITLE_STROKE = { WebkitTextStroke: `3px ${theme.outline}`, paintOrder: "stroke fill" } as const;

// first line / words in gold: the planner's highlight is not passed to the hook, so the last 1-2 words
// of the title (usually the question's key) are gold. Whitespace-safe, keeps the original text.
const goldTail = (text: string) => {
  const parts = text.split(/(\s+)/);
  const words = parts.map((p, i) => [p, i] as const).filter(([p]) => p.trim());
  const n = words.length >= 5 ? 2 : words.length >= 2 ? 1 : 0;
  const gold = new Set(words.slice(words.length - n).map(([, i]) => i));
  return parts.map((p, i) => (gold.has(i) ? <span key={i} style={{ color: theme.highlight }}>{p}</span> : p));
};

// Hook title: the first ~3 s tell the viewer what question this reel answers (first frame = the cover too).
// Fully visible on frame 0 (no entry animation): the thumbnail and the first 0.3 s matter most.
export const HookTitle: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const out = interpolate(frame, [durationInFrames - Math.round(0.15 * fps), durationInFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: out, pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(10,18,15,0.72) 0%, rgba(10,18,15,0.5) 30%, rgba(10,18,15,0) 48%)" }} />
      <div
        style={{
          position: "absolute",
          top: 230,
          left: 70,
          right: 70,
          textAlign: "center",
          fontFamily: sans,
          fontWeight: 800,
          fontSize: text.length > 60 ? 74 : 86,
          lineHeight: 1.12,
          color: "#FFFFFF",
          textShadow: TITLE_SHADOW,
          textWrap: "balance",
          ...TITLE_STROKE,
        }}
      >
        {goldTail(text)}
      </div>
    </AbsoluteFill>
  );
};
