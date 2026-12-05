// part-reveal: things standing in front move aside and the subject lights again.
// slots: subject, left (2), right (2). anchors: part, solid.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Item } from "../catalog/shapes";
import { C } from "../engine";
import { SceneLighting } from "../SceneLighting";
import type { Timed } from "../storyboard.ts";
import { opening, Room, SceneProps, Shadow, Template, ease, lin, scaler } from "./shared";

const beats = (t: Timed) => {
  const b = scaler(t, 85);
  const { part, solid } = t.anchors;
  return { subject: opening(t, [b(2), b(26)]), part: [part - 4, solid + 6], solid: [solid, solid + 14] };
};

const Scene: React.FC<SceneProps> = ({ t, places: [subject, l1, l2, r1, r2], seed }) => {
  const f = useCurrentFrame();
  const k = beats(t);
  const part = ease(f, k.part[0], k.part[1]);
  const lit = lin(f, k.solid[0], k.solid[1]);
  return (
    <AbsoluteFill>
      <Room floor={1200} wall={[C.night, C.emerald]} ground={C.wood}>
        <circle cx={540} cy={940} r={340} fill="#F2C97D" opacity={0.16 * lit} style={{ filter: "blur(70px)" }} />
        <Shadow x={540} y={1200} w={260} />
        <Item p={subject} draw={ease(f, k.subject[0], k.subject[1])} solid={lit} />
        {[[l1, l2], [r1, r2]].map((side, i) => (
          <g key={i} transform={`translate(${(i ? 310 : -310) * part} 0)`}>
            {side.map((p, j) => <Item key={j} p={p} draw={1} solid={1} />)}
          </g>
        ))}
      </Room>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 920, r: 480, power: 0.12 + 0.68 * lit, flicker: 0.05 }]} />
    </AbsoluteFill>
  );
};

export const PartReveal: Template = {
  Scene,
  sfx: (t) => {
    const k = beats(t);
    return [{ name: "whoosh_transition", at: k.part[0] }, { name: "materialize_chime", at: k.solid[0] }];
  },
};
