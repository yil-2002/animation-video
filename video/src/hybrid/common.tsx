// Shared layers of the Hybrid Bashar 2.5D templates: palette, background push, the hero cut-out with its own
// 2.5D parallax and contact shadow, soft golden light pools, noise bokeh, film grain and vignette.
// No WebGL anywhere: plain CSS transforms / gradients, safe and fast with --gl=swangle on CPU-only CI.
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D, noise3D } from "@remotion/noise";

export const W = 1080;
export const H = 1920;
export const PALETTE = {
  night: "#0D2B2A",
  emerald: "#163834",
  gold: "#D49A42",
  sand: "#F2C97D",
  cedar: "#5C3D28",
  earth: "#2A1F1A",
  ink: "#FFFFFF",
};
export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const ease = Easing.bezier(0.45, 0, 0.25, 1);
export const src = (p: string) => (p.startsWith("http") ? p : staticFile(p));

// 0..1 over the scene (its <Sequence>), eased
export const useProgress = (): number => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], { ...clamp, easing: ease });
};

// the AI background: a slow push-in (the hero layer moves 1.02-1.05x more -> 2.5D depth)
export const BG_ZOOM = 0.035;
export const Background: React.FC<{ file: string; origin?: string; shiftX?: number; shiftY?: number; zoom?: number }> = ({
  file,
  origin = "50% 55%",
  shiftX = 0,
  shiftY = 0,
  zoom = BG_ZOOM,
}) => {
  const p = useProgress();
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img
        src={src(file)}
        style={{
          width: W, height: H, objectFit: "cover", transformOrigin: origin,
          transform: `translate(${shiftX}px, ${shiftY}px) scale(${1 + zoom * p})`,
        }}
      />
    </AbsoluteFill>
  );
};

// hero cut-outs (natural size, for the aspect ratio)
const HERO_SIZE: Record<string, [number, number]> = {
  "01_back_standing_fg.png": [286, 906],
  "02_side_walking_fg.png": [443, 980],
  "03_desk_writing_fg.png": [546, 562],
  "04_field_contemplating_fg.png": [283, 955],
  "05_dua_hands_fg.png": [457, 1121],
};
export const heroAspect = (file: string): number => {
  const s = HERO_SIZE[file.split("/").pop() || ""];
  return s ? s[0] / s[1] : 0.32;
};

// The hero: feet on (x, feetY), `height` px tall. Parallax: grows `extra` (0.02-0.05) more than the background
// over the scene, from his feet, so he separates from the plate; a soft contact shadow sits on the floor.
export const Hero: React.FC<{
  file: string;
  x: number;
  feetY: number;
  height: number;
  extra?: number;
  bobY?: number;
  shadow?: number;
  flip?: boolean;
}> = ({ file, x, feetY, height, extra = 0.04, bobY = 0, shadow = 0.6, flip = false }) => {
  const p = useProgress();
  const frame = useCurrentFrame();
  const width = height * heroAspect(file);
  const scale = 1 + (BG_ZOOM + extra) * p;
  const breathe = 1 + 0.004 * Math.sin(frame / 22); // a barely visible breath: alive, never wobbly
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute", left: x - width * 0.62, top: feetY - 26, width: width * 1.24, height: 52,
          borderRadius: "50%", opacity: shadow, transform: `scale(${scale})`, transformOrigin: "50% 50%",
          background: "radial-gradient(ellipse at center, rgba(6,14,12,0.85) 0%, rgba(6,14,12,0.35) 45%, rgba(6,14,12,0) 72%)",
          filter: "blur(3px)",
        }}
      />
      <Img
        src={src(file)}
        style={{
          position: "absolute", left: x - width / 2, top: feetY - height + bobY, width, height,
          transformOrigin: "50% 100%", transform: `scale(${scale * breathe})${flip ? " scaleX(-1)" : ""}`,
          filter: "drop-shadow(0 0 14px rgba(242,201,125,0.18))",
        }}
      />
    </AbsoluteFill>
  );
};

// a soft golden light pool (radial gradient: no box edges, ever)
export const Glow: React.FC<{ x: number; y: number; rx: number; ry: number; opacity: number; color?: string }> = ({
  x, y, rx, ry, opacity, color = PALETTE.sand,
}) => (
  <div
    style={{
      position: "absolute", left: x - rx, top: y - ry, width: 2 * rx, height: 2 * ry, opacity,
      mixBlendMode: "screen", pointerEvents: "none",
      background: `radial-gradient(ellipse at center, ${color}cc 0%, ${color}55 35%, ${color}00 70%)`,
    }}
  />
);

export const Bokeh: React.FC<{ seed: string | number; count?: number; rise?: number }> = ({ seed, count = 12, rise = 1 }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ mixBlendMode: "screen", pointerEvents: "none" }}>
      {Array.from({ length: count }, (_, i) => {
        const bx = (noise2D(`${seed}x`, i, 0) + 1) / 2;
        const by = (noise2D(`${seed}y`, i, 0) + 1) / 2;
        const t = frame / 220;
        const x = bx * W + noise3D(`${seed}dx`, i, 0, t) * 110;
        const y = by * H - frame * rise * (0.3 + bx * 0.45) + noise3D(`${seed}dy`, i, 0, t) * 80;
        const r = 9 + ((noise2D(`${seed}r`, i, 1) + 1) / 2) * 26;
        const tw = 0.18 + 0.28 * ((noise3D(`${seed}a`, i, 0, frame / 40) + 1) / 2);
        return (
          <div
            key={i}
            style={{
              position: "absolute", left: x - r, top: (((y % H) + H) % H) - r, width: 2 * r, height: 2 * r,
              borderRadius: "50%", opacity: tw, filter: `blur(${r / 3}px)`,
              background: `radial-gradient(circle, ${PALETTE.sand} 0%, ${PALETTE.gold}88 45%, transparent 70%)`,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

export const Grain: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ opacity: 0.06, mixBlendMode: "overlay", pointerEvents: "none" }}>
      <svg width={W} height={H}>
        <filter id="hb-grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={frame % 12} />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width={W} height={H} filter="url(#hb-grain)" />
      </svg>
    </AbsoluteFill>
  );
};

export const Vignette: React.FC = () => (
  <AbsoluteFill
    style={{ pointerEvents: "none", background: "radial-gradient(ellipse at 50% 45%, transparent 58%, rgba(4,14,13,0.55) 100%)" }}
  />
);

// deterministic 0..1 random from a seed (no Math.random: frames must render identically on any machine)
export const rnd = (seed: number, k: number): number => {
  const x = Math.sin(seed * 9301 + k * 49297) * 233280;
  return x - Math.floor(x);
};

// the top 0-16 % stays a calm dark sky: the arch logo (y 8.5 %) never sits on a sun, moon or bright dome
export const TopSafeZone: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: Math.round(0.2 * H),
      background: "linear-gradient(to bottom, rgba(6,16,15,0.88) 0%, rgba(6,16,15,0.62) 45%, rgba(6,16,15,0) 100%)" }} />
  </AbsoluteFill>
);
