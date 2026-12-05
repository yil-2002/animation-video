// pour: a vessel and cups on a low table, the vessel pours into each; then more comforts are drawn around.
// slots: extras (3: low left, low right, high left). anchors: vesselSolid, extras, extrasSolid.
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { Item } from "../catalog/shapes";
import { C, ramp, rect } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 138);
  const { vesselSolid: v, extras: e, extrasSolid: s } = t.anchors;
  return { draw: opening(t, [b(3), b(30)]), pour: [b(34), b(84)], solid: [v, v + 16], extra: [e, e + 30], extraSolid: [s, s + 14], length: b(50) };
};

const Scene: React.FC<SceneProps> = ({ t, places: [pot, a, b, c, low, right, high], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const [from, to] = k.pour;
  const cups = [a, b, c];
  const pour = ease(f, from, from + 12) * (1 - ease(f, to - 12, to));
  const into = Math.min(2, Math.floor(ramp(f, from + 8, to - 8, Easing.linear) * 3));
  const potX = interpolate(ease(f, from - 8, to), [0, 1], [a.x + 270, c.x + 270]);
  const x = pour > 0 ? potX : pot.x;
  const y = pot.y - 150 * pour;
  const extra = ease(f, k.extra[0], k.extra[1]);
  const extraSolid = lin(f, k.extraSolid[0], k.extraSolid[1]);
  return (
    <AbsoluteFill>
      <Room floor={1230} wall={[C.night, C.emerald]} ground={C.wood} push={[1.035, 1]}>
        <path d={rect(90, 1060, 900, 40, 18)} fill="#A87C4E" />
        <path d={rect(150, 1100, 34, 140)} fill="#6A4829" />
        <path d={rect(896, 1100, 34, 140)} fill="#6A4829" />
        {cups.map((cup, i) => (
          <g key={cup.x}>
            <Item p={cup} draw={ease(f, k.draw[0] + i * 4, k.draw[1] + i * 4)} solid={lin(f, k.solid[0], k.solid[1])} />
            {pour > 0.9 && into === i ? (
              // from the tilted spout tip into the cup
              <path d={`M ${x - 250} ${y - 93} C ${x - 272} ${y - 70} ${cup.x} ${y - 40} ${cup.x} 996`} fill="none" stroke="#E5A56B" strokeWidth={8} strokeLinecap="round" />
            ) : null}
            {f > k.solid[1] ? <path d={`M ${cup.x} 978 q ${14 * Math.sin(f / 13 + i)} -28 0 -54 t 0 -54`} fill="none" stroke="#F4E3C1" strokeWidth={3} opacity={0.25} /> : null}
          </g>
        ))}
        <Item p={pot} x={x} y={y} rotate={-24 * pour} draw={ease(f, k.draw[0], k.draw[1])} solid={lin(f, k.solid[0], k.solid[1])} />
        <Item p={low} draw={extra} solid={extraSolid} />
        <Item p={right} draw={extra} solid={extraSolid} />
        <Item p={high} rotate={-14 + 3 * Math.sin(f / 15)} draw={extra} solid={extraSolid} />
      </Room>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 960, r: 520, power: 0.42, flicker: 0.04 }]}
        cones={[{ points: [[640, 130], [820, 130], [900, 1230], [250, 1230]], power: 0.18 }]} dust={16} />
    </AbsoluteFill>
  );
};

export const Pour: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [
      { name: "draw_line", at: k.draw[0] },
      { name: "pencil_write", at: k.pour[0], volume: 0.6, frames: k.length },
      { name: "materialize_chime", at: k.solid[0], volume: 0.8 },
    ];
  },
};
