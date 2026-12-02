import React from "react";
import { AbsoluteFill, Sequence } from "remotion";
import type { HybridProps } from "./schema";
import { sans, serif, theme } from "./theme";
import { SceneView } from "./hybrid/HybridBasharReel";

// Profile-grid cover, 1080x1920 (Instagram's grid shows the middle 1080x1440, y 240-1680): the opening scene
// a little after its start (columns already landed, the sapling up), a deep emerald wash and the topic title in
// white with a warm gold rule - every cover of the series in the same Hybrid Bashar look.
export const Cover: React.FC<HybridProps> = ({ cover, scenes, brand }) => {
  const title = (cover?.title || "").trim();
  const size = title.length > 26 ? 88 : title.length > 16 ? 104 : 120;
  return (
    <AbsoluteFill style={{ backgroundColor: "#0D2B2A" }}>
      {scenes[0] ? (
        <Sequence from={-110}>
          <SceneView scene={scenes[0]} />
        </Sequence>
      ) : null}
      <AbsoluteFill
        style={{ background: "radial-gradient(ellipse 85% 34% at 50% 46%, rgba(8,26,24,0.78) 0%, rgba(8,26,24,0.45) 55%, rgba(8,26,24,0) 100%)" }}
      />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 90px", top: -120 }}>
        <div style={{ fontFamily: sans, fontWeight: 600, fontSize: 30, letterSpacing: 4, color: "rgba(255,255,255,0.8)" }}>{brand}</div>
        <div style={{ width: 120, height: 4, borderRadius: 2, background: theme.highlight, margin: "30px 0 34px" }} />
        <div
          style={{
            fontFamily: sans, fontWeight: 800, fontSize: size, lineHeight: 1.08, color: "#FFFFFF", textAlign: "center",
            textShadow: "0 4px 18px rgba(0,0,0,0.6)", textWrap: "balance",
          }}
        >
          {title}
        </div>
        {cover?.speaker ? (
          <div style={{ fontFamily: serif, fontStyle: "italic", fontWeight: 700, fontSize: 40, color: theme.highlight, marginTop: 36 }}>
            {cover.speaker}
          </div>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
