// The signature mechanic, Blueprint -> Solid: every shape is first drawn as a thin warm-cream line (evolvePath),
// then a short flash of light turns the drawing into the flat-colour object. Put it inside an <svg>.
import React from "react";
import { evolvePath, getLength, getPointAtLength, interpolatePath } from "@remotion/paths";
import { C, clamp } from "./engine";
import { interpolate } from "remotion";

export type Shape = {
  d: string;
  fill?: string; // solid colour ("none" = stays a line)
  stroke?: string; // solid-state line colour
  strokeWidth?: number; // solid-state line width
  morphTo?: string; // second outline the shape turns into (driven by the `morph` prop)
};

export const BlueprintPath: React.FC<{
  shapes: Shape[];
  draw: number; // 0..1: the drawing appears, shape after shape
  solid: number; // 0..1: flash, then the filled object
  lineWidth?: number;
  stagger?: number; // 0..0.9: how much of `draw` is spent staggering the shapes
  tip?: boolean; // a glowing point rides the end of the line being drawn
  morph?: number; // 0..1: shapes with `morphTo` turn into it
}> = ({ shapes, draw, solid, lineWidth = 1.8, stagger = 0.5, tip = true, morph = 0 }) => {
  const flash = Math.sin(Math.PI * Math.min(1, Math.max(0, solid)));
  const fill = interpolate(solid, [0.25, 0.85], [0, 1], clamp);
  const blue = 1 - interpolate(solid, [0.45, 1], [0, 1], clamp);
  const n = shapes.length;
  return (
    <g style={{ filter: flash > 0.02 ? `drop-shadow(0 0 ${6 + 26 * flash}px rgba(255,226,166,${0.9 * flash}))` : undefined }}>
      {shapes.map((shape, i) => {
        const s = shape.morphTo && morph > 0
          ? { ...shape, d: interpolatePath(Math.min(1, morph), shape.d, shape.morphTo) }
          : shape;
        const start = n > 1 ? (i / (n - 1)) * stagger : 0;
        const p = interpolate(draw, [start, start + (1 - stagger)], [0, 1], clamp);
        const dash = p > 0 ? evolvePath(p, s.d) : null;
        const head = tip && p > 0.01 && p < 0.99 ? getPointAtLength(s.d, p * getLength(s.d)) : null;
        return (
          <React.Fragment key={i}>
            {fill > 0 ? (
              <path d={s.d} fill={s.fill ?? "none"} stroke={s.stroke ?? "none"} strokeWidth={s.strokeWidth ?? 0}
                strokeLinecap="round" strokeLinejoin="round" opacity={fill} />
            ) : null}
            {dash && blue + flash > 0.01 ? (
              <path d={s.d} fill="none" stroke={C.cream} strokeWidth={lineWidth + 1.6 * flash} strokeLinecap="round"
                strokeLinejoin="round" strokeDasharray={dash.strokeDasharray} strokeDashoffset={dash.strokeDashoffset}
                opacity={Math.max(blue, flash * 0.9)}
                style={{ filter: "drop-shadow(0 0 5px rgba(242,201,125,0.75))" }} />
            ) : null}
            {head ? (
              <circle cx={head.x} cy={head.y} r={lineWidth * 2.2} fill="#FFF3D6"
                style={{ filter: "drop-shadow(0 0 9px rgba(255,214,138,0.95))" }} />
            ) : null}
          </React.Fragment>
        );
      })}
    </g>
  );
};
