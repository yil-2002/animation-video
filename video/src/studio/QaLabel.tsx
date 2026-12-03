// Caption strip of one contact-sheet cell (scripts/qa_grid.mjs): the ffmpeg here has no drawtext filter.
import React from "react";
import { AbsoluteFill } from "remotion";

export const QaLabel: React.FC<{ text: string }> = ({ text }) => (
  <AbsoluteFill style={{ background: "#000", color: "#F4E3C1", justifyContent: "center", alignItems: "center", font: "600 26px sans-serif" }}>
    {text}
  </AbsoluteFill>
);
