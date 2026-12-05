// shelf-collect: five things are drawn on shelves, each turns solid exactly on its word.
// slots: shelves (5 groups). anchors: item1..item5.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Item } from "../catalog/shapes";
import { C, pop, rect } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 196);
  return { draw: opening(t, [b(4), b(34)]), words: [1, 2, 3, 4, 5].map((n) => t.anchors[`item${n}`]) };
};

const Scene: React.FC<SceneProps> = ({ t, places, seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const draw = ease(f, k.draw[0], k.draw[1]);
  const hop = (at: number) => (f < at ? 0 : (1 - pop(f, at, 9)) * -26);
  const groups = [0, 1, 2, 3, 4].map((g) => places.filter((p) => p.group === g));
  return (
    <AbsoluteFill>
      <Room floor={1330} wall={[C.night, "#143B3E"]} ground={C.wood}>
        {[720, 1030, 1330].map((y) => (
          <g key={y}>
            <path d={rect(110, y, 860, 26, 8)} fill="#8F673F" />
            <path d={rect(110, y + 20, 860, 10, 4)} fill="#5E3F24" />
          </g>
        ))}
        {groups.map((group, i) => (
          <g key={i} transform={`translate(0 ${hop(k.words[i])})`}>
            {group.map((p, j) => (
              <Item key={j} p={p} tilt={4 * Math.sin(f / 14)} draw={draw} solid={lin(f, k.words[i], k.words[i] + 14)} />
            ))}
          </g>
        ))}
      </Room>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 420, r: 620, power: 0.35 }]}
        cones={[{ points: [[430, 160], [650, 160], [1000, 1330], [80, 1330]], power: 0.2 }]} dust={18} />
    </AbsoluteFill>
  );
};

export const ShelfCollect: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [{ name: "draw_line", at: k.draw[0] }, ...k.words.map((w) => ({ name: "soft_thud", at: w + 6, volume: 0.8 }))];
  },
};
