// v8.1 Bashar film cut: one 2.2-3.8 s shot of the 3-act journey. A Veo clip (muted) or a Nano Banana Pro still
// with a slow cinematic camera move picked by its shot type; act 1's rain and its
// colour grade on top, so Veo clips and stills read as one 2D flat-vector film.
import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { Scene } from "../schema";
import { clamp, ease, H, PALETTE, Rain, src, W } from "./common";

const ORIGINS = ["50% 45%", "40% 55%", "60% 50%", "50% 60%"];

// camera of a still: [x0, x1, y0, y1, s0, s1] by shot type (a re-take runs the other way)
const MOVES: Record<string, number[]> = {
  wide_establishing: [-22, 22, 0, 0, 1.06, 1.1],
  low_angle_footsteps: [0, 0, 26, -12, 1.07, 1.12],
  macro_detail: [0, 0, 0, 0, 1.0, 1.1],
  over_shoulder_horizon: [0, 0, 8, -6, 1.03, 1.08],
};

const Still: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, durationInFrames], [0, 1], { ...clamp, easing: ease });
  const m = MOVES[s.shotType ?? "wide_establishing"] ?? MOVES.wide_establishing;
  const r = (s.take ?? 0) % 2 ? -1 : 1;
  const x = r * (m[0] + (m[1] - m[0]) * p);
  const y = r * (m[2] + (m[3] - m[2]) * p);
  const sc = (s.take ?? 0) % 2 ? m[5] - (m[5] - m[4]) * p : m[4] + (m[5] - m[4]) * p;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={src(s.bg)} style={{ width: W, height: H, objectFit: "cover", transformOrigin: ORIGINS[(s.seed ?? 0) % 4],
        transform: `translate(${x}px, ${y}px) scale(${sc})` }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- Vector 2.5D: one traveler layer + parallax
export const TRAVELER_SRC = "bashar/traveler_silhouette.png";
const FEET_Y = Math.round(0.668 * H); // on the ground plane the picture prompt asks for, above the caption zone
const SIL_RATIO = 449 / 1400; // width / height of the cut-out
const TRAVELER_H: Record<number, number> = { 1: 0.23, 2: 0.25, 3: 0.27 }; // share of the frame height
const RIM: Record<number, string> = {
  1: "drop-shadow(0 -3px 2px rgba(190,188,140,0.32))", // from above only: no pale contour around him
  2: "drop-shadow(0 -3px 2px rgba(232,190,116,0.55))",
  3: "drop-shadow(0 -4px 1px rgba(255,236,184,1)) drop-shadow(3px -1px 1px rgba(255,214,130,0.75)) drop-shadow(-3px -1px 1px rgba(255,214,130,0.75)) drop-shadow(0 -14px 20px rgba(244,201,122,0.6))",
};

const useProgress01 = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return interpolate(frame, [0, durationInFrames], [0, 1], { ...clamp, easing: ease });
};

// stage shot: the background drifts slowly, the traveler (nearer) a little more - 2.5D depth, not a flat zoom
const Stage: React.FC<{ s: Scene }> = ({ s }) => {
  const p = useProgress01();
  const act = s.act ?? 1;
  const r = (s.take ?? 0) % 2 ? -1 : 1;
  const drift = r * (p - 0.5);
  const h = Math.round(H * (TRAVELER_H[act] ?? 0.25));
  const w = Math.round(h * SIL_RATIO);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={src(s.bg)} style={{ width: W, height: H, objectFit: "cover", transformOrigin: `50% ${FEET_Y}px`,
        transform: `translateX(${drift * 16}px) scale(${1.05 + 0.025 * p})` }} />
      {s.fx === "mist" ? <Mist /> : null}
      <AbsoluteFill style={{ transformOrigin: `50% ${FEET_Y}px`, transform: `translateX(${drift * 34}px) scale(${1 + 0.045 * p})` }}>
        <div style={{ position: "absolute", left: W / 2 - w * 1.1, top: FEET_Y - 22, width: w * 2.2, height: 52,
          background: "radial-gradient(50% 50% at 50% 50%, rgba(1,7,8,0.85) 0%, rgba(1,7,8,0.45) 55%, rgba(1,7,8,0) 100%)" }} />
        <Img src={src(TRAVELER_SRC)} style={{ position: "absolute", left: (W - w) / 2, top: FEET_Y - h + 4, width: w,
          height: h, filter: RIM[act] ?? RIM[1] }} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// act 2: soft mist sliding low over the ground, behind the traveler
const Mist: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {[0, 1, 2].map((i) => (
        <div key={i} style={{ position: "absolute", width: 1300, height: 190 + i * 30, top: FEET_Y - 230 + i * 85,
          left: -420 + i * 230 + (i % 2 ? -1 : 1) * frame * (0.7 + i * 0.25), filter: "blur(34px)",
          background: "radial-gradient(50% 50% at 50% 50%, rgba(170,200,192,0.30) 0%, rgba(170,200,192,0) 100%)" }} />
      ))}
    </AbsoluteFill>
  );
};

// act 1: the lamp flickers softly; act 3: the sunrise breathes (frame-deterministic sines, no particles)
const Light: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [x, y] = s.light ?? [W / 2, H * 0.42];
  const flicker = s.fx === "rain";
  const o = flicker
    ? 0.2 + 0.07 * Math.sin(frame / 2.3) * Math.sin(frame / 7.1)
    : 0.24 + 0.14 * Math.sin((2 * Math.PI * frame) / (fps * 4));
  const size = flicker ? 460 : 1100;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", mixBlendMode: "screen" }}>
      <div style={{ position: "absolute", left: x - size / 2, top: y - size / 2, width: size, height: size, opacity: o,
        background: "radial-gradient(50% 50% at 50% 50%, rgba(255,214,132,0.95) 0%, rgba(255,196,110,0.35) 40%, rgba(255,196,110,0) 100%)" }} />
    </AbsoluteFill>
  );
};

const Clip: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const z = (s.zoom ?? 1) + 0.03 * interpolate(frame, [0, durationInFrames], [0, 1], clamp); // slow continuation
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: PALETTE.night }}>
      <AbsoluteFill style={{ transform: `scale(${z})`, transformOrigin: ORIGINS[(s.seed ?? 0) % 4] }}>
        <OffthreadVideo src={src(s.videoSrc as string)} muted trimBefore={Math.round((s.videoTrim ?? 0) * fps)}
          style={{ width: W, height: H, objectFit: "cover" }} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// one colour harmony for the whole film: the act's grade over every Veo clip and still
const GRADE: Record<number, string> = {
  1: "linear-gradient(180deg, rgba(13,43,42,0.34) 0%, rgba(18,53,52,0.22) 60%, rgba(13,43,42,0.36) 100%)",
  2: "linear-gradient(180deg, rgba(18,53,52,0.26) 0%, rgba(212,154,66,0.10) 55%, rgba(18,53,52,0.22) 100%)",
  3: "linear-gradient(180deg, rgba(242,201,125,0.12) 0%, rgba(212,154,66,0.14) 55%, rgba(22,56,52,0.18) 100%)",
};

export const FilmCut: React.FC<{ s: Scene }> = ({ s }) => (
  <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
    {s.videoSrc ? <Clip s={s} /> : s.traveler ? <Stage s={s} /> : <Still s={s} />}
    {!s.videoSrc && !s.traveler && s.fx === "mist" ? <Mist /> : null}
    <AbsoluteFill style={{ background: GRADE[s.act ?? 1] ?? GRADE[1], mixBlendMode: "multiply", pointerEvents: "none" }} />
    {s.fx === "rain" || s.fx === "glow" ? <Light s={s} /> : null}
    {s.fx === "rain" ? <Rain seed={s.seed ?? 1} /> : null}
  </AbsoluteFill>
);
