// The signature mechanic, Blueprint -> Solid: every shape is first drawn as a thin warm-cream line (evolvePath),
// then a short flash of light turns the drawing into the flat-colour object. Put it inside an <svg>.
import React from "react";
import { evolvePath } from "@remotion/paths";
import { C, clamp } from "./engine";
import { interpolate } from "remotion";

export type Shape = {
  d: string;
  fill?: string; // solid colour ("none" = stays a line)
  stroke?: string; // solid-state line colour
  strokeWidth?: number; // solid-state line width
};

export const BlueprintPath: React.FC<{
  shapes: Shape[];
  draw: number; // 0..1: the drawing appears, shape after shape
  solid: number; // 0..1: flash, then the filled object
  lineWidth?: number;
  stagger?: number; // 0..0.9: how much of `draw` is spent staggering the shapes
}> = ({ shapes, draw, solid, lineWidth = 1.8, stagger = 0.5 }) => {
  const flash = Math.sin(Math.PI * Math.min(1, Math.max(0, solid)));
  const fill = interpolate(solid, [0.25, 0.85], [0, 1], clamp);
  const blue = 1 - interpolate(solid, [0.45, 1], [0, 1], clamp);
  const n = shapes.length;
  return (
    <g style={{ filter: flash > 0.02 ? `drop-shadow(0 0 ${6 + 26 * flash}px rgba(255,226,166,${0.9 * flash}))` : undefined }}>
      {shapes.map((s, i) => {
        const start = n > 1 ? (i / (n - 1)) * stagger : 0;
        const p = interpolate(draw, [start, start + (1 - stagger)], [0, 1], clamp);
        const dash = p > 0 ? evolvePath(p, s.d) : null;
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
          </React.Fragment>
        );
      })}
    </g>
  );
};
