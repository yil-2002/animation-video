// pile-block: a window's light is blocked as things settle onto a pile in front of it.
// slots: items (5, bottom to top). anchors: light, dark.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Item, Window } from "../catalog/shapes";
import { pop } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 219);
  const { light, dark } = t.anchors;
  return { window: opening(t, [b(4), b(40)]), light: [light, light + 24], rise: [76, 96, 114, 134, 152].map(b), dark: [dark, dark + 18] };
};

const Scene: React.FC<SceneProps> = ({ t, places: [, ...items], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const light = lin(f, k.light[0], k.light[1]);
  const covered = k.rise.reduce((a, at) => a + ease(f, at, at + 22), 0) / k.rise.length;
  const dark = ease(f, k.dark[0], k.dark[1]);
  const glow = light * (1 - 0.65 * covered - 0.2 * dark);
  return (
    <AbsoluteFill>
      <Room floor={1170} wall={["#071A1C", "#17464A"]} ground="#2C2219">
        <Window light={glow} draw={ease(f, k.window[0], k.window[1])} solid={lin(f, k.light[0], k.light[1])} />
        {items.map((p, i) => {
          const at = k.rise[i];
          // drawn a little above its place, then it turns solid and settles onto the pile
          const land = f < at ? 0 : pop(f, at, 14);
          return (
            <g key={i} transform={`translate(0 ${-70 * (1 - land)})`}>
              <Item p={p} draw={ease(f, at - 18, at + 2)} solid={lin(f, at, at + 14)} />
            </g>
          );
        })}
      </Room>
      <AbsoluteFill style={{ background: "#03090A", opacity: 0.4 * dark }} />
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 540, r: 520, power: 0.65 * glow }]}
        cones={[{ points: [[380, 420], [700, 420], [980, 1300], [100, 1300]], power: 0.55 * glow }]} dust={26} />
    </AbsoluteFill>
  );
};

export const PileBlock: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [
      { name: "draw_line", at: k.window[0] },
      { name: "materialize_chime", at: k.light[0] },
      ...k.rise.map((r) => ({ name: "soft_thud", at: r + 7, volume: 0.8 })),
    ];
  },
};
