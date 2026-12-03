// Scene 2 - earning is written first: money bundles are drawn above the night desk (blueprint), a pencil writes
// lines in the notebook (action), the bundles turn solid and drop into a row (solid).
import React from "react";
import { getLength, getPointAtLength } from "@remotion/paths";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { BlueprintPath, Shape } from "../BlueprintPath";
import { SceneLighting } from "../SceneLighting";
import { C, H, W, clamp, ellipse, line, poly, pop, ramp, rect } from "../engine";

export const T2 = { draw: [4, 46], write: [48, 100], solid: [94, 108], fall: [106, 111, 116] } as const;

const DESK = 1010;
const XS = [372, 575, 778]; // between the lamp (right edge ~230) and the cup (~900)
const SIZE = 0.9;
const FROM_Y = 560;
const TO_Y = 1030; // centre of a resting bundle: bottom and shadow stay above the notebook (y 1100)

// one bundle of banknotes around (0,0): no portraits, no signs, no letters
const BUNDLE: Shape[] = [
  { d: rect(-100, 16, 200, 34, 6), fill: "#3F6B4C" },
  { d: rect(-103, -12, 206, 34, 6), fill: "#4E7F5A" },
  { d: poly([-82, -50], [82, -50], [104, -10], [-104, -10]), fill: "#77A982" },
  { d: ellipse(0, -30, 26, 13), fill: "#A9CDAE" },
  { d: poly([30, -50], [62, -50], [78, -10], [40, -10]), fill: "#E5A56B" },
  { d: rect(40, -10, 38, 60), fill: "#C9874F" },
];

const ROWS = [0, 1, 2, 3, 4].map((i) => {
  const y = 1150 + i * 38;
  const end = 800 + i * 6 - (i === 4 ? 90 : 0);
  return `M 575 ${y} q 18 -9 36 0 t 36 0 t 36 0 L ${end} ${y + 1}`;
});

const Pencil: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g transform={`translate(${x} ${y}) rotate(38)`}>
    <path d="M 0 0 L -11 -30 H 11 Z" fill="#E8C9A0" />
    <path d="M 0 0 L -4 -10 H 4 Z" fill={C.ink} />
    <path d={rect(-11, -190, 22, 160)} fill="#E5A56B" />
    <path d={rect(-3, -190, 6, 160)} fill="#C9874F" />
    <path d={rect(-11, -212, 22, 22, 5)} fill="#8C4A3C" />
  </g>
);

export const DeskScene: React.FC = () => {
  const frame = useCurrentFrame();
  const draw = ramp(frame, T2.draw[0], T2.draw[1]);
  const solid = ramp(frame, T2.solid[0], T2.solid[1], Easing.linear);
  const written = interpolate(frame, [T2.write[0], T2.write[1]], [0, ROWS.length], clamp);
  const row = Math.min(ROWS.length - 1, Math.floor(written));
  const tip = getPointAtLength(ROWS[row], getLength(ROWS[row]) * Math.min(1, written - row)) ?? { x: 575, y: 1150 };
  const arrive = ramp(frame, T2.write[0] - 14, T2.write[0]);
  const leave = ramp(frame, T2.write[1], T2.write[1] + 14);
  const push = interpolate(frame, [0, 160], [1.035, 1], clamp);
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.night} 0%, ${C.emerald} 52%, ${C.night} 100%)` }}>
      <AbsoluteFill style={{ transform: `scale(${push})`, transformOrigin: "50% 60%" }}>
        <svg width={W} height={H}>
          {/* night window */}
          <path d="M 760 462 V 316 C 760 262 818 236 850 220 C 882 236 940 262 940 316 V 462 Z" fill="#0A2224" stroke="#3A2D20" strokeWidth={13} />
          <path d={line([850, 226], [850, 460])} stroke="#3A2D20" strokeWidth={8} />
          <circle cx={896} cy={314} r={20} fill="#E9DDBB" />
          <circle cx={906} cy={308} r={18} fill="#0A2224" />
          {/* desk */}
          <path d={poly([40, DESK], [1040, DESK], [1130, 1420], [-50, 1420])} fill="#4A3726" />
          <path d={rect(-50, 1420, 1180, 46)} fill="#2C2219" />
          <path d={rect(0, 1466, W, H - 1466)} fill="#140F0A" />
          <path d={line([40, DESK + 2], [1040, DESK + 2])} stroke="#6B5238" strokeWidth={5} />
          {/* desk lamp */}
          <path d={ellipse(150, 1085, 78, 20)} fill="#17120C" />
          <path d="M 150 1080 L 92 870 L 205 725" fill="none" stroke="#17120C" strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" />
          <path d="M 184 700 C 230 665 292 690 318 758 L 196 790 Z" fill="#8C4A3C" />
          <path d={ellipse(257, 774, 62, 16)} fill="#FFDCA0" transform="rotate(-14 257 774)" />
          {/* cup */}
          <path d={ellipse(950, 1172, 80, 18)} fill="#B9A585" />
          <path d="M 900 1080 H 1000 C 998 1140 985 1170 950 1170 C 915 1170 902 1140 900 1080 Z" fill="#E9DDBB" />
          <path d="M 1000 1095 C 1042 1095 1036 1142 992 1140" fill="none" stroke="#E9DDBB" strokeWidth={11} />
          <path d={ellipse(950, 1080, 50, 10)} fill="#3A2616" />
          {[930, 966].map((x, i) => (
            <path key={x} d={`M ${x} 1058 q ${14 * Math.sin(frame / 14 + i)} -30 0 -58 t 0 -58`} fill="none" stroke="#F4E3C1" strokeWidth={3} opacity={0.22} strokeLinecap="round" />
          ))}
          {/* notebook */}
          <path d={poly([232, 1118], [540, 1104], [848, 1118], [905, 1368], [540, 1352], [175, 1368])} fill="#6E3B30" />
          <path d={poly([250, 1112], [537, 1100], [537, 1340], [200, 1352])} fill="#F1E6CC" />
          <path d={poly([543, 1100], [830, 1112], [880, 1352], [543, 1340])} fill="#F7EDD6" />
          {[1150, 1188, 1226, 1264, 1302].map((y) => <path key={y} d={line([270, y], [505, y - 4])} stroke="#B8A98A" strokeWidth={3} />)}
          {ROWS.map((d, i) => {
            const p = Math.min(1, Math.max(0, written - i));
            if (!p) return null;
            const len = getLength(d);
            return <path key={i} d={d} fill="none" stroke="#33475A" strokeWidth={5} strokeLinecap="round" strokeDasharray={len} strokeDashoffset={len * (1 - p)} />;
          })}
          {/* the goal */}
          {XS.map((x, i) => {
            const fall = pop(frame, T2.fall[i], 12);
            const y = interpolate(fall, [0, 1], [FROM_Y + (i === 1 ? -50 : 0) + 6 * Math.sin(frame / 16 + i) * (1 - fall), TO_Y]);
            return (
              <g key={x}>
                <ellipse cx={x} cy={TO_Y + 47} rx={102} ry={13} fill="rgba(0,0,0,0.45)" opacity={Math.min(1, fall)} />
                <g transform={`translate(${x} ${y}) scale(${SIZE})`}>
                  <BlueprintPath shapes={BUNDLE} draw={ramp(frame, T2.draw[0] + i * 6, T2.draw[1] - 12 + i * 6)} solid={solid} />
                </g>
              </g>
            );
          })}
          {draw > 0 && frame >= T2.write[0] - 14 && leave < 1 ? (
            <g opacity={arrive * (1 - leave)}>
              <Pencil x={tip.x + 90 * (1 - arrive) + 90 * leave} y={tip.y - 70 * (1 - arrive) - 70 * leave} />
            </g>
          ) : null}
        </svg>
      </AbsoluteFill>
      <SceneLighting seed={2} lamps={[{ x: 262, y: 790, r: 230, power: 0.8, flicker: 0.03 }, { x: 480, y: 1180, r: 520, power: 0.34 }]}
        cones={[{ points: [[205, 770], [325, 752], [900, 1370], [130, 1370]], power: 0.34 }]} dust={20} />
    </AbsoluteFill>
  );
};
