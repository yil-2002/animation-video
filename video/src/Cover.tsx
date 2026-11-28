import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import type { ReelProps } from "./schema";
import { sans, serif, theme } from "./theme";

// Profile-grid cover, 1080x1920. Instagram's grid shows the middle 1080x1440 (y 240-1680), so everything
// that matters sits inside it: the hook picture full-bleed, a soft cream light in the middle, the topic title
// in big deep-green letters, a thin ochre rule, brand and speaker small. Calm, bookish, same look on every
// cover so the profile reads as one series.
const GLOW =
  "0 0 14px rgba(252,248,238,1), 0 0 30px rgba(252,248,238,1), 0 0 60px rgba(252,248,238,0.95), 0 0 100px rgba(252,248,238,0.85)";

export const Cover: React.FC<ReelProps> = ({ cover, beats, brand }) => {
  const src = cover?.src || beats[0]?.src || "placeholder.jpg";
  const title = (cover?.title || "").trim();
  const size = title.length > 26 ? 92 : title.length > 16 ? 108 : 124;
  return (
    <AbsoluteFill style={{ backgroundColor: "#e9dfcc" }}>
      <Img src={src.startsWith("http") ? src : staticFile(src)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      {/* warm wash: keeps the picture but makes every cover share one tone */}
      <AbsoluteFill style={{ background: "rgba(240,230,210,0.18)", mixBlendMode: "multiply" }} />
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 78% 30% at 50% 50%, rgba(248,243,232,0.94) 0%, rgba(248,243,232,0.75) 45%, rgba(248,243,232,0) 100%)",
        }}
      />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 90px" }}>
        <div style={{ fontFamily: sans, fontWeight: 700, fontSize: 30, letterSpacing: 9, color: theme.brand, textShadow: GLOW }}>
          {brand}
        </div>
        <div style={{ width: 120, height: 4, borderRadius: 2, background: theme.highlight, margin: "34px 0 38px" }} />
        <div
          style={{
            fontFamily: sans,
            fontWeight: 800,
            fontSize: size,
            lineHeight: 1.08,
            color: theme.ink,
            textAlign: "center",
            textShadow: GLOW,
            textWrap: "balance",
          }}
        >
          {title}
        </div>
        {cover?.speaker ? (
          <div style={{ fontFamily: serif, fontStyle: "italic", fontWeight: 700, fontSize: 40, color: theme.highlight, marginTop: 40, textShadow: GLOW }}>
            {cover.speaker}
          </div>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
