// Scene 1 - the goal and its foundation: the chest is drawn above the terrace (blueprint), stone steps rise
// (action), the traveler raises his hand and the solid golden chest settles onto it.
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { BlueprintPath, Shape } from "../BlueprintPath";
import { SceneLighting } from "../SceneLighting";
import { C, H, W, clamp, line, poly, pop, ramp, rect } from "../engine";

export const T1 = { draw: [4, 46], steps: [50, 58, 66, 74, 82], arm: [76, 106], solid: [96, 114], descend: 113, land: 125 } as const;

const FLOOR = 1300;
const MAN = { x: 420, h: 480 }; // feet centre and height; the split PNGs are 449x1400
const REST = { dx: MAN.x - 660, dy: 142 }; // the chest's resting place: on both raised hands, above his head

const CHEST: Shape[] = [
  { d: "M 530 500 C 530 430 575 405 660 405 C 745 405 790 430 790 500 Z", fill: "#C98F45" }, // lid
  { d: rect(530, 500, 260, 118, 12), fill: "#B27A36" },
  { d: rect(530, 492, 260, 20, 6), fill: "#F2C97D" },
  { d: "M 580 495 V 424 L 604 413 V 495 Z", fill: "#7A4E22" },
  { d: "M 716 495 V 413 L 740 424 V 495 Z", fill: "#7A4E22" },
  { d: rect(580, 512, 24, 106), fill: "#7A4E22" },
  { d: rect(716, 512, 24, 106), fill: "#7A4E22" },
  { d: rect(634, 486, 52, 58, 10), fill: "#F4E3C1" },
  { d: "M 660 502 a 8 8 0 1 0 0.1 0 M 660 516 V 530", fill: "none", stroke: "#5A3917", strokeWidth: 5 },
];

const Traveler: React.FC<{ raise: number; give: number }> = ({ raise, give }) => {
  const k = MAN.h / 1400;
  const style: React.CSSProperties = {
    position: "absolute", left: MAN.x - (449 * k) / 2, top: FLOOR - MAN.h + 6, width: 449 * k, height: MAN.h,
  };
  return (
    <AbsoluteFill style={{ filter: "drop-shadow(0 -3px 2px rgba(242,201,125,0.55)) drop-shadow(3px 0 2px rgba(242,201,125,0.3))" }}>
      <Img src={staticFile("blueprint/traveler_body.png")} style={style} />
      {/* both arms open upwards; they give a little under the weight */}
      <Img src={staticFile("blueprint/traveler_arm.png")}
        style={{ ...style, transformOrigin: `${352 * k}px ${285 * k}px`, transform: `rotate(${-150 * raise + give}deg)` }} />
      <Img src={staticFile("blueprint/traveler_arm_l.png")}
        style={{ ...style, transformOrigin: `${97 * k}px ${285 * k}px`, transform: `rotate(${150 * raise - give}deg)` }} />
    </AbsoluteFill>
  );
};

export const ChestScene: React.FC = () => {
  const frame = useCurrentFrame();
  const draw = ramp(frame, T1.draw[0], T1.draw[1]);
  const solid = ramp(frame, T1.solid[0], T1.solid[1], Easing.linear);
  const down = pop(frame, T1.descend, 13);
  const give = 5 * Math.sin(Math.PI * ramp(frame, T1.land - 3, T1.land + 11, Easing.linear)); // landing weight
  const raise = ramp(frame, T1.arm[0], T1.arm[1]);
  const push = interpolate(frame, [0, 155], [1, 1.035], clamp);
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.night} 0%, ${C.emerald} 46%, #1F4A48 64%, ${C.night} 100%)` }}>
      <AbsoluteFill style={{ transform: `scale(${push})`, transformOrigin: "50% 60%" }}>
        <svg width={W} height={H}>
          {/* far hills */}
          <path d="M0 1010 C 180 900 330 990 520 940 C 740 880 880 980 1080 900 V 1300 H 0 Z" fill="#0F3436" />
          <path d="M0 1120 C 220 1030 420 1140 660 1080 C 850 1035 960 1100 1080 1060 V 1300 H 0 Z" fill="#0B292B" />
          {/* terrace: parapet rail behind, wooden floor */}
          <path d={rect(0, 1196, W, 16)} fill="#3A2D20" />
          {Array.from({ length: 12 }, (_, i) => <path key={i} d={rect(18 + i * 95, 1212, 18, 92, 6)} fill="#2C2219" />)}
          <path d={rect(0, FLOOR, W, H - FLOOR)} fill={C.wood} />
          <path d={line([0, FLOOR + 2], [W, FLOOR + 2])} stroke={C.woodLight} strokeWidth={5} />
          {[140, 420, 700, 960].map((x) => (
            <path key={x} d={line([x, FLOOR + 6], [540 + (x - 540) * 1.9, H])} stroke="#1D160F" strokeWidth={3} />
          ))}
          {/* lantern on a post */}
          <path d={rect(118, 880, 14, 420)} fill="#1B140E" />
          <path d="M 125 880 C 125 840 165 835 178 858" fill="none" stroke="#1B140E" strokeWidth={10} />
          <path d={poly([150, 870], [206, 870], [198, 944], [158, 944])} fill="#F2C97D" />
          <path d={poly([144, 872], [178, 846], [212, 872])} fill="#1B140E" />
          <path d={rect(154, 944, 48, 10, 3)} fill="#1B140E" />
          {/* stone steps rise towards the goal */}
          {T1.steps.map((at, i) => {
            const p = pop(frame, at, 11);
            const h = 84 * (i + 1); // the top steps reach the goal's height
            const x = 560 + i * 104;
            return frame < at ? null : (
              <g key={i} transform={`translate(0 ${(1 - p) * (h + 40)})`} opacity={Math.min(1, p * 2)}>
                <path d={rect(x, FLOOR - h, 104, h)} fill="#6B6253" />
                <path d={rect(x - 4, FLOOR - h, 112, 16, 4)} fill="#A9987A" />
                <path d={line([x + 103, FLOOR - h + 16], [x + 103, FLOOR])} stroke="#4C453A" strokeWidth={6} />
              </g>
            );
          })}
          {/* the goal */}
          <g transform={`translate(${REST.dx * Math.min(1, down)} ${REST.dy * down + 5 * give * 0.4 + 5 * Math.sin(frame / 17) * (1 - Math.min(1, down))})`}>
            <BlueprintPath shapes={CHEST} draw={draw} solid={solid} />
          </g>
        </svg>
        <div style={{ position: "absolute", left: MAN.x - 130, top: FLOOR - 18, width: 260, height: 46,
          background: "radial-gradient(50% 50% at 50% 50%, rgba(0,0,0,0.75), rgba(0,0,0,0))" }} />
        <Traveler raise={raise} give={give} />
      </AbsoluteFill>
      <SceneLighting seed={1} lamps={[{ x: 178, y: 906, r: 330, power: 0.75, flicker: 0.1 },
        { x: MAN.x, y: 680, r: 360, power: 0.55 * ramp(frame, T1.solid[0], T1.solid[1] + 20) }]}
        cones={[{ points: [[560, 120], [760, 120], [900, 1260], [420, 1260]], power: 0.16 }]} dust={16} />
    </AbsoluteFill>
  );
};
