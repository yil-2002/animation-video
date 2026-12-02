// Brand marks in the bashar.uz layout: a minimal line-drawn oriental arch / door (the "Siroat Eshigi" symbol) at
// the top centre, the channel name small under the caption block. Both stay still for the whole reel.
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { sans } from "../theme";

export const ArchLogo: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    <svg
      width={56}
      height={64}
      viewBox="0 0 56 64"
      style={{ position: "absolute", top: 163 - 32, left: 540 - 28, opacity: 0.9, filter: "drop-shadow(0 2px 6px rgba(0,0,0,0.35))" }}
    >
      {/* outer pointed (ogee) arch on two jambs, the door inside it, a small keystone */}
      <path d="M6 62 V30 C6 17 16 8 28 2 C40 8 50 17 50 30 V62" fill="none" stroke="#FFFFFF" strokeWidth={2.6} strokeLinejoin="round" strokeLinecap="round" />
      <path d="M15 62 V33 C15 24 21 18 28 14 C35 18 41 24 41 33 V62" fill="none" stroke="#FFFFFF" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
      <path d="M28 22 V62" stroke="#FFFFFF" strokeWidth={1.6} strokeLinecap="round" />
      <circle cx={24.5} cy={44} r={1.5} fill="#FFFFFF" />
      <circle cx={31.5} cy={44} r={1.5} fill="#FFFFFF" />
      <path d="M2 62 H54" stroke="#FFFFFF" strokeWidth={2.6} strokeLinecap="round" />
    </svg>
  </AbsoluteFill>
);

// "siroat_eshigi": lower-case, no frame, at 84 % (y 1613) - above Instagram's buttons; fades in at 0.35 s
export const ChannelName: React.FC<{ name: string }> = ({ name }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const o = interpolate(frame, [0.35 * fps, 0.35 * fps + 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute", top: 1613, left: 0, right: 0, textAlign: "center", opacity: o,
          fontFamily: sans, fontWeight: 500, fontSize: 24, letterSpacing: "0.03em", color: "rgba(255,255,255,0.78)",
          textShadow: "0 2px 8px rgba(0,0,0,0.5)",
        }}
      >
        {name.replace(/^@/, "").toLowerCase()}
      </div>
    </AbsoluteFill>
  );
};
