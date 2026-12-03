// Object catalog: flat shapes for Blueprint -> Solid. Anchor = bottom centre (y negative upwards); "stall",
// "window" and "rug" are in screen coordinates. Bounding boxes live in boxes.ts - change both together.
import React from "react";
import { BlueprintPath, Shape } from "../BlueprintPath";
import { ellipse, line, poly, rect } from "../engine";
import type { ObjectRef, Placement } from "./boxes.ts";
import { UNIVERSAL } from "./universal.ts";

export const LANTERN: Shape[] = [
  { d: rect(-72, -22, 144, 22, 6), fill: "#3A2616" },
  { d: poly([-56, -22], [56, -22], [74, -182], [-74, -182]), fill: "#F2C97D" },
  { d: line([0, -24], [0, -180]), fill: "none", stroke: "#7A4E22", strokeWidth: 7 },
  { d: line([-65, -102], [65, -102]), fill: "none", stroke: "#7A4E22", strokeWidth: 7 },
  { d: poly([-92, -182], [92, -182], [42, -232], [-42, -232]), fill: "#3A2616" },
  { d: ellipse(0, -252, 22, 20), fill: "none", stroke: "#8A6234", strokeWidth: 8 },
];

export const crate = (w: number, h: number): Shape[] => [
  { d: rect(-w / 2, -h, w, h, 8), fill: "#7A5533" },
  { d: rect(-w / 2 + 18, -h + 18, w - 36, h - 36, 4), fill: "#8F673F" },
  { d: line([-w / 2 + 24, -24], [w / 2 - 24, -h + 24]), fill: "none", stroke: "#6A4829", strokeWidth: 22 },
  { d: rect(-w / 2, -h, w, 22, 6), fill: "#A87C4E" },
  { d: rect(-w / 2, -22, w, 22, 6), fill: "#5E3F24" },
];

// market scale, split so the beam and pans can tilt (BEAM_Y = pivot height)
export const BEAM_Y = -300;
export const ARM = 160;
export const SCALE_STAND: Shape[] = [
  { d: poly([-92, 0], [92, 0], [58, -30], [-58, -30]), fill: "#8A6234" },
  { d: rect(-9, -300, 18, 272), fill: "#B27A36" },
  { d: ellipse(0, -322, 17, 20), fill: "#F2C97D" },
];
export const SCALE_BEAM: Shape[] = [{ d: rect(-ARM - 12, -7, 2 * ARM + 24, 14, 7), fill: "#F2C97D" }];
export const PAN: Shape[] = [
  { d: line([0, 0], [-58, 128]), fill: "none", stroke: "#E9DDBB", strokeWidth: 3 },
  { d: line([0, 0], [58, 128]), fill: "none", stroke: "#E9DDBB", strokeWidth: 3 },
  { d: "M -70 128 H 70 C 62 164 34 174 0 174 C -34 174 -62 164 -70 128 Z", fill: "#C98F45" },
];

export const Scale: React.FC<{ x: number; y: number; s?: number; tilt: number; draw: number; solid: number; children?: React.ReactNode }> = ({
  x, y, s = 1, tilt, draw, solid, children,
}) => {
  const a = (tilt * Math.PI) / 180;
  const lw = 1.8 / s;
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <BlueprintPath shapes={SCALE_STAND} draw={draw} solid={solid} lineWidth={lw} />
      <g transform={`translate(0 ${BEAM_Y}) rotate(${tilt})`}>
        <BlueprintPath shapes={SCALE_BEAM} draw={draw} solid={solid} lineWidth={lw} />
      </g>
      {[-1, 1].map((side) => (
        <g key={side} transform={`translate(${side * ARM * Math.cos(a)} ${BEAM_Y + side * ARM * Math.sin(a)})`}>
          <BlueprintPath shapes={PAN} draw={draw} solid={solid} lineWidth={lw} />
        </g>
      ))}
      {children}
    </g>
  );
};

export const TEAPOT: Shape[] = [
  { d: "M -92 -20 C -140 -70 -120 -168 0 -172 C 120 -168 140 -70 92 -20 Z", fill: "#2F7A6C" },
  { d: rect(-70, -22, 140, 22, 8), fill: "#1F5B50" },
  { d: "M -52 -166 C -44 -204 44 -204 52 -166 Z", fill: "#3F9280" },
  { d: ellipse(0, -208, 15, 13), fill: "#F2C97D" },
  { d: "M -110 -108 C -150 -112 -158 -170 -196 -178 L -190 -194 C -140 -190 -138 -140 -102 -134 Z", fill: "#2F7A6C" },
  { d: "M 106 -132 C 178 -150 184 -44 98 -50", fill: "none", stroke: "#2F7A6C", strokeWidth: 20 },
  { d: "M -110 -92 Q 0 -66 110 -92", fill: "none", stroke: "#F2C97D", strokeWidth: 7 },
];

export const PIALA: Shape[] = [
  { d: "M -62 -66 H 62 C 56 -22 32 -8 0 -8 C -32 -8 -56 -22 -62 -66 Z", fill: "#E9DDBB" },
  { d: rect(-24, -10, 48, 10, 4), fill: "#B9A585" },
  { d: ellipse(0, -66, 62, 11), fill: "#F7EDD6", stroke: "#2F7A6C", strokeWidth: 5 },
];

export const CUSHION: Shape[] = [
  { d: "M -118 -6 C -142 -40 -138 -100 -112 -128 C -50 -110 50 -110 112 -128 C 138 -100 142 -40 118 -6 C 50 -22 -50 -22 -118 -6 Z", fill: "#8C4A3C" },
  { d: ellipse(0, -66, 17, 15), fill: "#E5A56B" },
  { d: "M -92 -98 Q 0 -78 92 -98", fill: "none", stroke: "#E5A56B", strokeWidth: 5 },
  { d: "M -96 -36 Q 0 -52 96 -36", fill: "none", stroke: "#E5A56B", strokeWidth: 5 },
];

export const BALL: Shape[] = [
  { d: ellipse(0, -78, 78, 78), fill: "#E9DDBB" },
  { d: poly([0, -110], [31, -88], [19, -50], [-19, -50], [-31, -88]), fill: "#3A2616" },
  { d: line([0, -110], [0, -155]), fill: "none", stroke: "#3A2616", strokeWidth: 5 },
  { d: line([31, -88], [74, -102]), fill: "none", stroke: "#3A2616", strokeWidth: 5 },
  { d: line([19, -50], [45, -14]), fill: "none", stroke: "#3A2616", strokeWidth: 5 },
  { d: line([-19, -50], [-45, -14]), fill: "none", stroke: "#3A2616", strokeWidth: 5 },
  { d: line([-31, -88], [-74, -102]), fill: "none", stroke: "#3A2616", strokeWidth: 5 },
];

export const KITE: Shape[] = [
  { d: poly([0, -250], [82, -158], [0, -40], [-82, -158]), fill: "#C9874F" },
  { d: poly([0, -250], [82, -158], [0, -158]), fill: "#E5A56B" },
  { d: poly([0, -158], [0, -40], [-82, -158]), fill: "#E5A56B" },
  { d: line([0, -250], [0, -40]), fill: "none", stroke: "#5A3917", strokeWidth: 4 },
  { d: line([-82, -158], [82, -158]), fill: "none", stroke: "#5A3917", strokeWidth: 4 },
  { d: "M 0 -40 q 30 14 0 28 t 8 24", fill: "none", stroke: "#E9DDBB", strokeWidth: 4 },
];

/** one object placed by its bottom centre */
export const Obj: React.FC<{ shapes: Shape[]; x: number; y: number; s?: number; draw: number; solid: number; rotate?: number }> = ({
  shapes, x, y, s = 1, draw, solid, rotate = 0,
}) => (
  <g transform={`translate(${x} ${y}) rotate(${rotate}) scale(${s})`}>
    <BlueprintPath shapes={shapes} draw={draw} solid={solid} lineWidth={1.8 / s} />
  </g>
);

// ---------------------------------------------------------------- market stall
const AWNING: Shape[] = [
  { d: rect(150, 540, 36, 700), fill: "#5E3F24" },
  { d: rect(894, 540, 36, 700), fill: "#5E3F24" },
  { d: "M 120 470 H 960 L 1000 570 H 80 Z", fill: "#8C4A3C" },
  ...[0, 1, 2, 3, 4, 5, 6, 7].map((i) => ({ d: `M ${80 + i * 115} 570 h 115 c -8 66 -107 66 -115 0 Z`, fill: i % 2 ? "#E9DDBB" : "#C9874F" })),
];
const COUNTER: Shape[] = [
  { d: rect(110, 1130, 860, 40, 8), fill: "#A87C4E" },
  { d: rect(150, 1170, 780, 150, 6), fill: "#6A4829" },
  { d: rect(200, 1200, 680, 90, 6), fill: "#7A5533" },
];
export const STALL: Shape[] = [...AWNING, ...COUNTER];

// ---------------------------------------------------------------- arched window
const WINDOW_D = "M 330 880 V 560 C 330 420 470 340 540 290 C 610 340 750 420 750 560 V 880 Z";
export const Window: React.FC<{ light: number; draw: number; solid: number }> = ({ light, draw, solid }) => (
  <g>
    <path d={WINDOW_D} fill="#E5A56B" opacity={0.45 * light} />
    <path d={WINDOW_D} fill="#FFE9C2" opacity={0.55 * light} />
    <BlueprintPath
      shapes={[
        { d: WINDOW_D, fill: "none", stroke: "#4A3220", strokeWidth: 24 },
        { d: line([540, 296], [540, 878]), fill: "none", stroke: "#4A3220", strokeWidth: 11 },
        { d: line([334, 650], [746, 650]), fill: "none", stroke: "#4A3220", strokeWidth: 11 },
        { d: rect(300, 878, 480, 28, 8), fill: "#6B5238" },
      ]}
      draw={draw}
      solid={solid}
    />
  </g>
);

// ---------------------------------------------------------------- prayer rug
// the rug lies in perspective: u across (-1..1), v from the far edge (0) to the near edge (1)
export const at = (u: number, v: number): [number, number] => [540 + u * (165 + 175 * v), 1025 + 300 * v];
export const quad = (u: number, v0: number, v1: number): string => poly(at(-u, v0), at(u, v0), at(u, v1), at(-u, v1));

export const RUG: Shape[] = [
  { d: quad(1, 0, 1), fill: "#14473F", stroke: "#F2C97D", strokeWidth: 5 },
  { d: quad(0.84, 0.07, 0.93), fill: "#1F5B50", stroke: "#E5A56B", strokeWidth: 3 },
  // mihrab arch, pointing away from us
  { d: `M ${at(-0.6, 0.84)} L ${at(-0.6, 0.42)} Q ${at(-0.55, 0.22)} ${at(0, 0.14)} Q ${at(0.55, 0.22)} ${at(0.6, 0.42)} L ${at(0.6, 0.84)} Z`,
    fill: "#0F3A34", stroke: "#F2C97D", strokeWidth: 4 },
  { d: poly(at(0, 0.34), at(0.14, 0.44), at(0, 0.54), at(-0.14, 0.44)), fill: "#E5A56B" },
  ...[-0.9, -0.72, -0.54, -0.36, -0.18, 0, 0.18, 0.36, 0.54, 0.72, 0.9].map((u) => ({
    d: line(at(u, 1), [at(u, 1)[0] + u * 6, at(u, 1)[1] + 26]), fill: "none", stroke: "#E9DDBB", strokeWidth: 4,
  })),
];

// ---------------------------------------------------------------- placing by id
const SHAPES = { ...UNIVERSAL, lantern: LANTERN, teapot: TEAPOT, piala: PIALA, cushion: CUSHION, ball: BALL, kite: KITE, stall: STALL, rug: RUG };

export const shapesOf = (o: ObjectRef): Shape[] => {
  if (o.id === "crate") return crate(o.w ?? 0, o.h ?? 0);
  if (o.id === "scale" || o.id === "window") throw new Error(`"${o.id}" is drawn by its own component`);
  return SHAPES[o.id];
};

/** any catalog object at its placement; x / y override the resting place while it moves */
export const Item: React.FC<{ p: Placement; draw: number; solid: number; rotate?: number; tilt?: number; x?: number; y?: number }> = ({
  p, draw, solid, rotate, tilt = 0, x = p.x, y = p.y,
}) => {
  if (p.obj.id === "scale") return <Scale x={x} y={y} s={p.s} tilt={tilt} draw={draw} solid={solid} />;
  if (p.obj.id === "stall" || p.obj.id === "rug") return <BlueprintPath shapes={shapesOf(p.obj)} draw={draw} solid={solid} />;
  return <Obj shapes={shapesOf(p.obj)} x={x} y={y} s={p.s} rotate={rotate} draw={draw} solid={solid} />;
};
