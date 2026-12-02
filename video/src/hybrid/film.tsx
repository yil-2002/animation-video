// v8.1 Bashar film cut: one 2.2-3.8 s shot of the 3-act journey. A Veo clip (muted) or a Nano Banana Pro still
// with a slow cinematic camera move picked by its shot type; the act's atmosphere (rain / golden dust) and its
// colour grade on top, so Veo clips and stills read as one 2D gouache film.
import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D, noise3D } from "@remotion/noise";
import type { Scene } from "../schema";
import { clamp, ease, H, PALETTE, Rain, src, W } from "./common";

const ORIGINS = ["50% 45%", "40% 55%", "60% 50%", "50% 60%"];

// camera of a still: [x0, x1, y0, y1, s0, s1] by shot type (a re-take runs the other way)
const MOVES: Record<string, number[]> = {
  wide_establishing: [-22, 22, 0, 0, 1.06, 1.1],
  low_angle_footsteps: [0, 0, 26, -12, 1.07, 1.12],
  side_profile_rim: [18, -18, 0, 0, 1.06, 1.09],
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

// warm golden dust / pollen drifting slowly upwards (acts 2-3)
export const GoldDust: React.FC<{ seed: number; count?: number }> = ({ seed, count = 26 }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ mixBlendMode: "screen", pointerEvents: "none" }}>
      {Array.from({ length: count }, (_, i) => {
        const bx = (noise2D(`gd${seed}x`, i, 0) + 1) / 2;
        const by = (noise2D(`gd${seed}y`, i, 0) + 1) / 2;
        const x = bx * W + noise3D(`gd${seed}dx`, i, 0, frame / 160) * 60;
        const y = ((by * H - frame * (0.6 + bx)) % H + H) % H;
        const r = 2 + ((noise2D(`gd${seed}r`, i, 1) + 1) / 2) * 4;
        return <div key={i} style={{ position: "absolute", left: x, top: y, width: 2 * r, height: 2 * r, borderRadius: "50%",
          opacity: 0.35 + 0.35 * ((noise3D(`gd${seed}a`, i, 0, frame / 30) + 1) / 2),
          background: `radial-gradient(circle, ${PALETTE.sand} 0%, ${PALETTE.gold}00 70%)`, filter: "blur(0.6px)" }} />;
      })}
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
    {s.videoSrc ? <Clip s={s} /> : <Still s={s} />}
    <AbsoluteFill style={{ background: GRADE[s.act ?? 1] ?? GRADE[1], mixBlendMode: "multiply", pointerEvents: "none" }} />
    {s.fx === "rain" ? <Rain seed={s.seed ?? 1} /> : null}
    {s.fx === "dust" ? <GoldDust seed={s.seed ?? 1} /> : null}
  </AbsoluteFill>
);
