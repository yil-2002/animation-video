// The contract of one scene file (video/src/reels/<slug>/SceneNN.tsx): a default export with its picture and sounds.
import type React from "react";
import type { FoleyEvent } from "../blueprint/foley.ts";

export type SceneProps = {
  frames: number; // length of the scene; animate inside 0..frames
  at: (wordIndex: number) => number; // local frame on which that word of reel.json starts
  seed: number;
};

export type SceneModule = {
  Component: React.FC<SceneProps>;
  foley?: (props: SceneProps) => FoleyEvent[]; // local frames
};
