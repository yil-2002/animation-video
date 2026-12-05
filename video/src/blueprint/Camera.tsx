// Wraps the picture (never the captions or the brand marks) in the shared visual rhythm.
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { beatFrames, cameraAt } from "./rhythm.ts";
import type { Word } from "./storyboard.ts";

export const Camera: React.FC<{ sceneStarts: number[]; total: number; words: Word[]; children: React.ReactNode }> = ({
  sceneStarts, total, words, children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const beats = beatFrames(sceneStarts, total, words.map((w) => Math.round((w.startMs / 1000) * fps)), fps);
  const c = cameraAt(frame, beats, total);
  return <AbsoluteFill style={{ transform: `translate(${c.x}px, ${c.y}px) scale(${c.scale})` }}>{children}</AbsoluteFill>;
};
