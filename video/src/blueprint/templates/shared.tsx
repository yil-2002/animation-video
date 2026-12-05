// What every template shares: the room (wall, floor, slow push), contact shadows, timing and the contract.
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { H, W, clamp, line, ramp, rect } from "../engine";
import type { Placement } from "../catalog/boxes.ts";
import { FPS, type Timed } from "../storyboard.ts";
import { TEMPLATES } from "./meta.ts";

export type Sfx = { name: string; at: number; volume?: number; frames?: number }; // local frame
export type SceneProps = { t: Timed; places: Placement[]; seed: number };
export type Template = { Scene: React.FC<SceneProps>; sfx: (t: Timed) => Sfx[] };

/** internal beats were tuned for refFrames: they stretch with the scene, words (anchors) do not */
// A held scene (longer than the template's maximum) keeps the beats of the maximum and then rests.
export const scaler = (t: Timed, refFrames: number) => (v: number): number =>
  Math.round((v * Math.min(t.frames, TEMPLATES[t.template].seconds[1] * FPS)) / refFrames);
// 0-second hook: the reel's very first drawing is already under way on frame 0
export const opening = (t: Timed, [from, to]: number[]): number[] => [t.index ? from : from - 24, to];
export const lin = (f: number, from: number, to: number) => ramp(f, from, to, Easing.linear);
export const ease = (f: number, from: number, to: number) => ramp(f, from, to);

export const Room: React.FC<{ floor: number; wall: [string, string]; ground: string; push?: [number, number]; children: React.ReactNode }> = ({
  floor, wall, ground, push = [1, 1.035], children,
}) => {
  const frame = useCurrentFrame();
  const s = interpolate(frame, [0, 220], push, clamp);
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${wall[0]} 0%, ${wall[1]} 55%, ${wall[0]} 100%)` }}>
      <AbsoluteFill style={{ transform: `scale(${s})`, transformOrigin: "50% 60%" }}>
        <svg width={W} height={H}>
          <path d={rect(0, floor, W, H - floor)} fill={ground} />
          <path d={line([0, floor + 3], [W, floor + 3])} stroke="#6B5238" strokeWidth={6} />
          {[-300, 60, 330, 750, 1020, 1380].map((x) => (
            <path key={x} d={line([540 + (x - 540) * 0.55, floor + 6], [540 + (x - 540) * 1.7, H])} stroke="rgba(0,0,0,0.35)" strokeWidth={3} />
          ))}
          {children}
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Shadow: React.FC<{ x: number; y: number; w: number; o?: number }> = ({ x, y, w, o = 1 }) => (
  <ellipse cx={x} cy={y + 4} rx={w / 2} ry={15} fill="rgba(0,0,0,0.45)" opacity={o} />
);
