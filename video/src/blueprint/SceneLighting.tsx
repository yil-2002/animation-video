// Layer 2: lamp glow with a soft flicker, a window's volumetric light cone and slow dust that only shows in light.
import React from "react";
import { noise2D } from "@remotion/noise";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { H, W, rnd } from "./engine";

export type Lamp = { x: number; y: number; r: number; power?: number; flicker?: number };
export type Cone = { points: [number, number][]; power?: number }; // 4 corners: source edge first, floor edge last

const Dust: React.FC<{ x: number; y: number; w: number; h: number; count: number; seed: number }> = ({ x, y, w, h, count, seed }) => {
  const frame = useCurrentFrame();
  return (
    <>
      {Array.from({ length: count }, (_, i) => {
        const k = seed * 100 + i;
        const px = x + rnd(k) * w + 22 * noise2D(`dx${k}`, frame / 90, 0);
        const py = y + ((rnd(k + 3) * h + frame * (0.12 + 0.2 * rnd(k + 4))) % h) + 8 * noise2D(`dy${k}`, 0, frame / 70);
        const edge = Math.sin(Math.PI * ((py - y) / h)); // fades in and out, never pops
        return <circle key={i} cx={px} cy={py} r={1 + 1.6 * rnd(k + 5)} fill="#FFE3B0" opacity={0.34 * edge * (0.5 + 0.5 * rnd(k + 6))} />;
      })}
    </>
  );
};

export const SceneLighting: React.FC<{ lamps?: Lamp[]; cones?: Cone[]; dust?: number; seed?: number; breathe?: number }> = ({
  lamps = [],
  cones = [],
  dust = 22,
  seed = 1,
  breathe = 0,
}) => {
  const frame = useCurrentFrame();
  const swell = 1 + breathe * Math.sin((2 * Math.PI * frame) / 120);
  return (
    <AbsoluteFill style={{ pointerEvents: "none", mixBlendMode: "screen" }}>
      <svg width={W} height={H}>
        <defs>
          <radialGradient id={`lamp-${seed}`}>
            <stop offset="0%" stopColor="#FFD68A" stopOpacity={0.85} />
            <stop offset="38%" stopColor="#E5A56B" stopOpacity={0.28} />
            <stop offset="100%" stopColor="#E5A56B" stopOpacity={0} />
          </radialGradient>
          <linearGradient id={`cone-${seed}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFDCA0" stopOpacity={0.62} />
            <stop offset="100%" stopColor="#E5A56B" stopOpacity={0.04} />
          </linearGradient>
        </defs>
        {lamps.map((l, i) => {
          const f = (l.flicker ?? 0) * noise2D(`lamp${seed}-${i}`, frame / 6, 0) + 0.025 * noise2D(`air${seed}-${i}`, frame / 45, 0);
          return <circle key={i} cx={l.x} cy={l.y} r={l.r * swell} fill={`url(#lamp-${seed})`} opacity={((l.power ?? 0.6) + f) * swell} />;
        })}
        {cones.map((c, i) => {
          const xs = c.points.map((p) => p[0]);
          const ys = c.points.map((p) => p[1]);
          return (
            <g key={i}>
              <polygon points={c.points.map((p) => p.join(",")).join(" ")} fill={`url(#cone-${seed})`}
                opacity={(c.power ?? 0.6) * swell} style={{ filter: "blur(16px)" }} />
              <Dust x={Math.min(...xs)} y={Math.min(...ys)} w={Math.max(...xs) - Math.min(...xs)}
                h={Math.max(...ys) - Math.min(...ys)} count={dust} seed={seed + i} />
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};
