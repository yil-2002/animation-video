// Post cover (1080x1920): the reel's own symbol (reels/<slug>/Cover.tsx) under a 2-4 word title. Instagram's profile
// grid shows the central 1080x1080 square (y 420..1500), so title, symbol and handle all stay inside it.
import React from "react";
import { AbsoluteFill } from "remotion";
import { ArchLogo } from "../hybrid/Brand";
import { sans } from "../theme"; // loads Inter and Amiri
import { C } from "../blueprint/engine";

export const CoverFrame: React.FC<{ title: string; handle: string; Art: React.FC }> = ({ title, handle, Art }) => (
  <AbsoluteFill style={{ backgroundColor: C.night }}>
    <Art />
    <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(2,8,9,0.82) 20%, rgba(2,8,9,0) 40%, rgba(2,8,9,0) 68%, rgba(2,8,9,0.85) 76%)" }} />
    <ArchLogo />
    <div style={{
      position: "absolute", top: 480, left: 90, width: 900, textAlign: "center", textWrap: "balance",
      fontFamily: sans, fontWeight: 800, fontSize: 108, lineHeight: 1.08, letterSpacing: "-0.02em", color: "#FFFFFF",
      textShadow: "0 6px 30px rgba(0,0,0,0.75)",
    }}>
      {title}
    </div>
    <div style={{
      position: "absolute", top: 1420, left: 0, right: 0, textAlign: "center", fontFamily: sans, fontWeight: 500,
      fontSize: 34, letterSpacing: "0.04em", color: C.warm,
    }}>
      {"@" + handle.replace(/^@/, "").toLowerCase()}
    </div>
  </AbsoluteFill>
);
