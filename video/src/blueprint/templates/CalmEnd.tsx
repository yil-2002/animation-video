// calm-end: window light settles on the prayer rug; nobody in the picture. anchors: solid.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Item, Window, quad } from "../catalog/shapes";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 113);
  const { solid } = t.anchors;
  return { draw: opening(t, [b(2), b(34)]), light: [b(14), b(56)], solid: [solid, solid + 18] };
};

const Scene: React.FC<SceneProps> = ({ t, places: [window, rug], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const light = ease(f, k.light[0], k.light[1]);
  const solid = lin(f, k.solid[0], k.solid[1]);
  return (
    <AbsoluteFill>
      <Room floor={990} wall={["#071A1C", "#17464A"]} ground="#2C2219" push={[1, 1.04]}>
        <g transform={`translate(${window.x} ${window.y}) scale(${window.s})`}>
          <Window light={0.35 + 0.65 * light} draw={1} solid={1} />
        </g>
        <path d={quad(1.08, 0.02, 1.05)} fill="rgba(0,0,0,0.35)" opacity={solid} style={{ filter: "blur(14px)" }} />
        <Item p={rug} draw={ease(f, k.draw[0], k.draw[1])} solid={solid} />
        <ellipse cx={540} cy={1170} rx={230} ry={70} fill="#FFE9C2" opacity={0.1 * light} style={{ filter: "blur(30px)" }} />
      </Room>
      <SceneLighting seed={seed} breathe={0.07 * light}
        lamps={[{ x: 540, y: 560, r: 440, power: 0.25 + 0.3 * light }, { x: 540, y: 1165, r: 430, power: 0.3 * light }]}
        cones={[{ points: [[400, 430], [680, 430], [880, 1380], [200, 1380]], power: 0.12 + 0.34 * light }]} dust={30} />
    </AbsoluteFill>
  );
};

export const CalmEnd: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [{ name: "draw_line", at: k.draw[0] }, { name: "materialize_chime", at: k.solid[0] }];
  },
};
