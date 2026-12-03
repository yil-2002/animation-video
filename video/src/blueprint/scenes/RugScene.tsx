// Scene 3 - the calm end: the prayer rug and the tasbih are drawn in a quiet room (blueprint), sunlight pours
// through the window onto them (action), they turn solid and the light breathes (solid). Nobody in the picture.
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { BlueprintPath, Shape } from "../BlueprintPath";
import { SceneLighting } from "../SceneLighting";
import { RUG, quad } from "../catalog/shapes";
import { C, H, W, clamp, ellipse, line, poly, pop, ramp, rect } from "../engine";

export const T3 = { draw: [4, 52], beads: [16, 58], light: [54, 98], solid: [100, 122] } as const;

const FLOOR = 990;

const BEADS: Shape[] = Array.from({ length: 33 }, (_, i) => {
  const a = -Math.PI / 2 + (2 * Math.PI * (i + 0.5)) / 33;
  const sin = Math.sin(a);
  const x = 235 + Math.cos(a) * 62 * (0.45 + 0.55 * ((sin + 1) / 2)); // narrow at the nail, wide below
  return { d: ellipse(x, 700 + sin * 135, 11, 11), fill: i % 11 === 0 ? "#F2C97D" : "#9A5B32" };
});
const TASSEL: Shape[] = [
  { d: rect(226, 842, 18, 26, 6), fill: "#F2C97D" },
  { d: poly([228, 868], [242, 868], [256, 935], [214, 935]), fill: "#8C4A3C" },
];

export const RugScene: React.FC = () => {
  const frame = useCurrentFrame();
  const light = ramp(frame, T3.light[0], T3.light[1]);
  const solid = ramp(frame, T3.solid[0], T3.solid[1], Easing.linear);
  const settle = pop(frame, T3.solid[0] + 6, 10);
  const push = interpolate(frame, [0, 155], [1, 1.04], clamp);
  const lift = frame < T3.solid[0] + 6 ? 0 : (1 - settle) * -18;
  const sway = 1.6 * Math.sin(frame / 22) * Math.exp(-frame / 160);
  return (
    <AbsoluteFill style={{ background: C.wood }}>
      <AbsoluteFill style={{ transform: `scale(${push})`, transformOrigin: "50% 62%" }}>
        <svg width={W} height={H}>
          <defs>
            <linearGradient id="wall" x1="1" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#5A412C" />
              <stop offset="60%" stopColor={C.wood} />
              <stop offset="100%" stopColor="#1C1510" />
            </linearGradient>
            <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#E5A56B" />
              <stop offset="100%" stopColor="#FFE9C2" />
            </linearGradient>
          </defs>
          <rect width={W} height={FLOOR} fill="url(#wall)" />
          {/* arched window */}
          <path d="M 640 800 V 490 C 640 390 730 340 790 300 C 850 340 940 390 940 490 V 800 Z" fill="url(#sky)" opacity={0.55 + 0.45 * light} />
          <path d="M 640 800 V 490 C 640 390 730 340 790 300 C 850 340 940 390 940 490 V 800 Z" fill="none" stroke="#2C2219" strokeWidth={22} />
          <path d={line([790, 305], [790, 800])} stroke="#2C2219" strokeWidth={10} />
          <path d={line([642, 620], [938, 620])} stroke="#2C2219" strokeWidth={10} />
          <path d={rect(612, 800, 356, 24, 6)} fill="#6B5238" />
          {/* floor boards */}
          <path d={rect(0, FLOOR, W, H - FLOOR)} fill="#3A2A1C" />
          <path d={line([0, FLOOR + 3], [W, FLOOR + 3])} stroke="#6B5238" strokeWidth={7} />
          {[-300, 60, 330, 750, 1020, 1380].map((x) => (
            <path key={x} d={line([540 + (x - 540) * 0.55, FLOOR + 6], [540 + (x - 540) * 1.7, H])} stroke="#261B11" strokeWidth={3} />
          ))}
          {/* tasbih on its nail */}
          <circle cx={235} cy={556} r={8} fill="#1B140E" />
          <g transform={`rotate(${sway} 235 556) translate(235 556) scale(0.8) translate(-235 -556)`}>
            <path d={line([235, 556], [235, 565])} stroke="#6B5238" strokeWidth={4} />
            <BlueprintPath shapes={[...BEADS, ...TASSEL]} draw={ramp(frame, T3.beads[0], T3.beads[1])} solid={solid} stagger={0.8} lineWidth={2.2} />
          </g>
          {/* the rug */}
          <path d={quad(1.08, 0.02, 1.05)} fill="rgba(0,0,0,0.35)" opacity={solid} style={{ filter: "blur(14px)" }} />
          <g transform={`translate(0 ${lift})`}>
            <BlueprintPath shapes={RUG} draw={ramp(frame, T3.draw[0], T3.draw[1])} solid={solid} />
          </g>
        </svg>
      </AbsoluteFill>
      <SceneLighting seed={3} breathe={0.07 * light}
        lamps={[{ x: 790, y: 560, r: 430, power: 0.25 + 0.35 * light }, { x: 540, y: 1165, r: 430, power: 0.32 * light }]}
        cones={[{ points: [[650, 440], [930, 440], [880, 1400], [180, 1400]], power: 0.12 + 0.42 * light }]} dust={34} />
    </AbsoluteFill>
  );
};
