// The same brand marks on every story reel: emerald-night grade, the arch on top, the signature below.
import React from "react";
import { AbsoluteFill } from "remotion";
import { ArchLogo } from "../hybrid/Brand";
import { sans } from "../theme";
import { SIGNATURE } from "./safezone.ts";

// static: memo keeps it from being rebuilt on every caption frame
export const BrandFrame: React.FC = React.memo(() => (
  <>
    <AbsoluteFill style={{
      pointerEvents: "none",
      background: "radial-gradient(120% 90% at 50% 45%, rgba(7,26,28,0) 52%, rgba(7,26,28,0.62) 100%), linear-gradient(180deg, rgba(7,26,28,0.55) 0%, rgba(7,26,28,0) 16%)",
    }} />
    <ArchLogo />
    <div style={{
      position: "absolute", top: 1613, left: 0, right: 0, textAlign: "center", fontFamily: sans, fontWeight: 500,
      fontSize: 26, letterSpacing: "0.04em", color: "rgba(244,227,193,0.85)", textShadow: "0 2px 8px rgba(0,0,0,0.5)",
    }}>
      {SIGNATURE}
    </div>
  </>
));
