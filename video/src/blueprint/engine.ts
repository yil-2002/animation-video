// Motion Engine v2 (blueprint_2d): palette and frame-deterministic timing. Rules: .claude/skills/bashar-director.
import { Easing, interpolate, spring } from "remotion";

export const W = 1080;
export const H = 1920;
export const FPS = 30;

export const C = {
  night: "#071A1C",
  emerald: "#0D2B2E",
  teal: "#17464A",
  wood: "#2C2219",
  woodLight: "#4A3726",
  warm: "#E5A56B",
  gold: "#F2C97D",
  cream: "#F4E3C1",
  ink: "#0A1012",
};

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** 0..1 between two local frames, eased (a word that comes early still gives a one-frame ramp, never an error) */
export const ramp = (frame: number, from: number, to: number, easing = Easing.inOut(Easing.cubic)): number =>
  interpolate(frame, [from, Math.max(to, from + 1)], [0, 1], { ...clamp, easing });

/** a settle with a small overshoot, starting at local frame `at` */
export const pop = (frame: number, at: number, damping = 12): number =>
  spring({ frame: frame - at, fps: FPS, config: { damping, stiffness: 120, mass: 0.8 } });

export const rnd = (n: number): number => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

// path builders (screen coordinates, one subpath each: evolvePath draws a single stroke)
export const rect = (x: number, y: number, w: number, h: number, r = 0): string =>
  r
    ? `M ${x + r} ${y} H ${x + w - r} Q ${x + w} ${y} ${x + w} ${y + r} V ${y + h - r} Q ${x + w} ${y + h} ${x + w - r} ${y + h} H ${x + r} Q ${x} ${y + h} ${x} ${y + h - r} V ${y + r} Q ${x} ${y} ${x + r} ${y} Z`
    : `M ${x} ${y} H ${x + w} V ${y + h} H ${x} Z`;

export const ellipse = (cx: number, cy: number, rx: number, ry: number): string =>
  `M ${cx - rx} ${cy} A ${rx} ${ry} 0 1 0 ${cx + rx} ${cy} A ${rx} ${ry} 0 1 0 ${cx - rx} ${cy} Z`;

export const line = (...p: [number, number][]): string => p.map(([x, y], i) => `${i ? "L" : "M"} ${x} ${y}`).join(" ");

export const poly = (...p: [number, number][]): string => `${line(...p)} Z`;
