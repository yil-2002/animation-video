import React from "react";
import { Video } from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  random,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { Beat } from "./schema";
import { DepthImage } from "./DepthImage";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const resolve = (src: string) => (src.startsWith("http") ? src : staticFile(src));
const isVideo = (src: string) => /\.(mp4|webm|mov)(\?|$)/i.test(src);

// Slow "camera" move over the illustration – the reference reels never sit fully still.
// Constant speed (not ease-in-out): the picture is still moving when the cut comes, so the
// transition carries the motion on instead of stopping and restarting (motion-doctrine "phase" rule),
// and a long phrase drifts as slowly as a short one. Everything rests on a 1.06 base so the
// zoom-through transitions can shrink the frame a little without showing the paper edge.
const BASE = 1.06;
const ZOOM_PER_S = 0.022; // 2.2 % per second
const MAX_ZOOM = 0.11;
// k = 1..1.6 from the vocal accent (emph): a hard-hit phrase gets a wider push-in
const useCamera = (motion: Beat["motion"], accentAt: number | null, k = 1) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const t = frame / fps;
  const total = Math.min(MAX_ZOOM * k, (ZOOM_PER_S * k * durationInFrames) / fps);
  // gentle start only (first 0.4 s) – then a steady drift
  const ramp = interpolate(t, [0, 0.4], [0.5, 1], { ...clamp, easing: Easing.out(Easing.quad) });
  const z = Math.min(total, ZOOM_PER_S * k * t * ramp);
  // the emphasis word gives a small extra push-in, timed to the voice (ease-out, no bounce)
  const accent =
    accentAt === null ? 0 : 0.018 * interpolate(t, [accentAt, accentAt + 0.6], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  switch (motion) {
    case "zoomIn":
      return { scale: BASE + z + accent, x: 0, y: 0 };
    case "zoomOut":
      return { scale: BASE + total - z, x: 0, y: 0 };
    case "panUp":
      return { scale: BASE + 0.06, x: 0, y: 50 - Math.min(100, 32 * t) };
    default:
      return { scale: BASE + 0.25 * z + accent, x: 0, y: 0 };
  }
};

// Floating dust specks or falling leaves, deterministic per beat.
const Particles: React.FC<{ kind: Beat["particles"]; seed: string }> = ({ kind, seed }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (kind === "none") return null;
  const n = kind === "dust" ? 26 : 7;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {Array.from({ length: n }).map((_, i) => {
        const r = (k: string) => random(`${seed}-${i}-${k}`);
        const t = frame / fps;
        if (kind === "dust") {
          const x = r("x") * 1080 + Math.sin(t * 0.6 + i) * 22;
          const y = ((r("y") * 1920 - t * (14 + r("v") * 20)) % 1920 + 1920) % 1920;
          const s = 3 + r("s") * 6;
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: x,
                top: y,
                width: s,
                height: s,
                borderRadius: s,
                background: "rgba(255,248,230,0.85)",
                filter: "blur(1.2px)",
                opacity: 0.35 + 0.4 * Math.sin(t * 1.3 + i * 2) ** 2,
              }}
            />
          );
        }
        const x = r("x") * 1080 + Math.sin(t * 1.1 + i) * 60;
        const y = ((r("y") * 1920 + t * (90 + r("v") * 70)) % 2100) - 100;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x,
              top: y,
              width: 34,
              height: 18,
              borderRadius: "0 100% 0 100%",
              background: i % 2 ? "#c9a25c" : "#9fb36b",
              opacity: 0.85,
              rotate: `${t * 70 + r("r") * 360}deg`,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

// Paper grain on top of everything, like the watercolour reference.
const Grain: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: "none", mixBlendMode: "multiply", opacity: 0.18 }}>
    <svg width="1080" height="1920">
      <filter id="grain">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter="url(#grain)" />
    </svg>
  </AbsoluteFill>
);

const HOOK_PARALLAX = 1.6;

// leadS = how many seconds before the phrase this picture appears (cut pulled into the breath)
export const BeatScene: React.FC<{ beat: Beat; index: number; leadS?: number }> = ({ beat, index, leadS = 0 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const hw = beat.words.find((w) => w.highlight);
  const accentAt = hw ? leadS + (hw.startMs - beat.startMs) / 1000 : null;
  const emph = beat.emph ?? 0;
  const cam = useCamera(beat.motion, accentAt, 1 + 0.6 * emph);
  const [fx, fy] = beat.focus ?? [0.5, 0.5]; // Ken Burns toward the subject (from the depth map)
  // camera "punch" when the phrase starts on a strong vocal accent: +3 %, eases off in ~0.4 s
  const punch = 1 + 0.03 * emph * Math.exp(-Math.max(0, frame / fps - leadS) / 0.18);
  // only the very first picture fades in; every other one arrives through its transition
  const opacity = index === 0 ? interpolate(frame, [0, 0.16 * fps], [0, 1], clamp) : 1;
  const style: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    scale: String(cam.scale),
    translate: `${cam.x}px ${cam.y}px`,
    transformOrigin: `${fx * 100}% ${fy * 100}%`, // Ken Burns toward the subject
  };
  return (
    <AbsoluteFill style={{ opacity, backgroundColor: "#e9dfcc" }}>
      <AbsoluteFill style={{ scale: String(punch), transformOrigin: `${fx * 100}% ${fy * 100}%` }}>
      {isVideo(beat.src) ? (
        // the clip already moves: no extra camera on top (stacked motion reads as shake)
        <Video src={resolve(beat.src)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      ) : beat.depth ? (
        // the opening hook frame gets ~1.6x the parallax: one big subject in depth reads as "alive" at once
        <DepthImage src={resolve(beat.src)} depth={resolve(beat.depth)} motion={beat.motion} boost={beat.hookFrame ? HOOK_PARALLAX : 1} focus={beat.focus} emph={emph} />
      ) : (
        <Img src={resolve(beat.src)} style={style} />
      )}
      </AbsoluteFill>
      <Particles kind={beat.particles} seed={`b${index}`} />
      <Grain />
    </AbsoluteFill>
  );
};
