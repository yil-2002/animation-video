// reveal-hide: the subject is drawn and lights up, a cover arrives and slides in front of it.
// slots: subject, cover. anchors: coverSolid, slide.
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { Item } from "../catalog/shapes";
import { C } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Shadow, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 152);
  const { coverSolid, slide } = t.anchors;
  return {
    subject: opening(t, [b(4), b(40)]), lit: [b(40), b(56)], cover: [b(56), b(86)],
    coverSolid: [coverSolid, coverSolid + 14], slide: [slide, slide + b(32)], draw: b(32),
  };
};

const Scene: React.FC<SceneProps> = ({ t, places: [subject, cover], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const slide = ease(f, k.slide[0], k.slide[1]);
  const coverX = interpolate(slide, [0, 1], [cover.x - 403, cover.x]);
  const lit = lin(f, k.lit[0], k.lit[1]) * (1 - 0.8 * slide);
  return (
    <AbsoluteFill>
      <Room floor={1200} wall={[C.night, C.emerald]} ground={C.wood}>
        <circle cx={700} cy={990} r={300} fill="#F2C97D" opacity={0.1 * lin(f, k.lit[0], k.lit[1])} style={{ filter: "blur(60px)" }} />
        <Shadow x={700} y={1200} w={240} />
        <Item p={subject} draw={ease(f, k.subject[0], k.subject[1])} solid={lin(f, k.lit[0], k.lit[1])} />
        <Shadow x={coverX} y={1250} w={360} o={lin(f, k.coverSolid[0], k.coverSolid[1])} />
        <Item p={cover} x={coverX} draw={ease(f, k.cover[0], k.cover[1])} solid={lin(f, k.coverSolid[0], k.coverSolid[1])} />
      </Room>
      <SceneLighting seed={seed} lamps={[{ x: 700, y: 985, r: 420, power: 0.75 * lit, flicker: 0.06 * lit }]}
        cones={[{ points: [[640, 150], [780, 150], [1000, 1200], [420, 1200]], power: 0.14 }]} dust={14} />
    </AbsoluteFill>
  );
};

export const RevealHide: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [
      { name: "draw_line", at: k.subject[0] },
      { name: "materialize_chime", at: k.lit[0], volume: 0.7 },
      { name: "draw_line", at: k.cover[0], volume: 0.8, frames: k.draw },
      { name: "whoosh_transition", at: k.slide[0] },
    ];
  },
};
