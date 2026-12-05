// weigh: a backdrop and a scale are drawn, coins fall into one pan, each turns solid on its word.
// slots: backdrop. anchors: instrumentSolid, backdropSolid.
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { Item } from "../catalog/shapes";
import { C, ramp } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 190);
  const { instrumentSolid: i, backdropSolid: d } = t.anchors;
  return { draw: opening(t, [b(4), b(56)]), coins: [b(50), b(64), b(74)], instrument: [i, i + 16], backdrop: [d, d + 18], sway: [b(80), b(90)] };
};

const Scene: React.FC<SceneProps> = ({ t, places: [backdrop, scale], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const weight = k.coins.map((at) => ease(f, at, at + 14)).reduce((a, b) => a + b, 0) / 3;
  const tilt = -9 * weight + 3 * Math.sin(f / 9) * Math.max(0, 1 - (f - k.sway[1]) / 90) * (f > k.sway[0] ? 1 : 0);
  const a = (tilt * Math.PI) / 180;
  const s = scale.s ?? 1;
  const panX = scale.x - s * 160 * Math.cos(a);
  const panY = scale.y + s * (-300 - 160 * Math.sin(a) + 128);
  return (
    <AbsoluteFill>
      <Room floor={1240} wall={[C.night, C.teal]} ground="#2C2219">
        <Item p={backdrop} draw={ease(f, k.draw[0], k.draw[1])} solid={lin(f, k.backdrop[0], k.backdrop[1])} />
        <Item p={scale} tilt={tilt} draw={ease(f, k.draw[0], k.draw[1])} solid={lin(f, k.instrument[0], k.instrument[1])} />
        {k.coins.map((at, i) => {
          if (f < at) return null;
          const fall = ramp(f, at, at + 14, Easing.in(Easing.quad));
          const x = panX + [-34, 30, -2][i];
          const y = interpolate(fall, [0, 1], [640, panY - 12 - i * 5]);
          return (
            <g key={i}>
              <ellipse cx={x} cy={y} rx={30} ry={13} fill="#F2C97D" stroke="#8A6234" strokeWidth={3} />
              <ellipse cx={x} cy={y - 3} rx={19} ry={7} fill="none" stroke="#C98F45" strokeWidth={2} />
            </g>
          );
        })}
      </Room>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 660, r: 520, power: 0.34 + 0.2 * lin(f, k.backdrop[0], k.backdrop[1]), flicker: 0.02 }]}
        cones={[{ points: [[430, 590], [650, 590], [960, 1240], [120, 1240]], power: 0.3 }]} dust={18} />
    </AbsoluteFill>
  );
};

export const Weigh: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [
      { name: "draw_line", at: k.draw[0] },
      ...k.coins.map((c) => ({ name: "soft_thud", at: c + 13, volume: 0.6 })),
      { name: "materialize_chime", at: k.instrument[0], volume: 0.8 },
      { name: "materialize_chime", at: k.backdrop[0], volume: 0.6 },
    ];
  },
};
