import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Easing, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { sans, theme } from "./theme";
import { TransitionSeries } from "@remotion/transitions";
import { Captions } from "./Captions";
import { pictureStarts, planCuts, presentationFor, timingFor } from "./transitions";
import { BeatScene } from "./scenes";
import type { ReelProps } from "./schema";

// logo placement: "corner" = top-right badge for the whole video, "under" = big logo above the watermark,
// "outro" = logo card on the last 1.5 s
export const Reel: React.FC<ReelProps> = ({ audioSrc, brand, beats: rawBeats, logo = "none", hook, endCta, outroMs = 0, sfx = false }) => {
  const { fps } = useVideoConfig();
  // no sideways drift: it read as the picture sliding off (user feedback 2026-11-18).
  // Old plans may still ask for panLeft/panRight – turn them into a gentle push-in / pull-out instead.
  const beats = rawBeats.map((b, i) =>
    b.motion === "panLeft" || b.motion === "panRight" ? { ...b, motion: i % 2 ? ("zoomOut" as const) : ("zoomIn" as const) } : b,
  );
  const src = audioSrc.startsWith("http") ? audioSrc : staticFile(audioSrc);
  const cuts = planCuts(beats, fps);
  // frame-exact beat boundaries (rounded once, so pictures and captions share them)
  const edges = beats.map((b) => Math.round((b.startMs / 1000) * fps));
  const end = Math.round((beats[beats.length - 1].endMs / 1000) * fps);
  edges.push(end);
  // pictures change in the breath before each phrase; captions keep the exact phrase edges
  const pics = pictureStarts(beats, cuts, edges, fps);
  pics.push(end);
  return (
    <AbsoluteFill style={{ backgroundColor: "#e9dfcc" }}>
      {/* pictures: each one is extended by the transition that follows it, so the next picture
          still starts exactly when its phrase starts and the whole video keeps the audio length */}
      <TransitionSeries>
        {beats.map((b, i) => {
          const dur = Math.max(1, pics[i + 1] - pics[i]);
          const cut = cuts[i];
          return (
            <React.Fragment key={i}>
              <TransitionSeries.Sequence name={`beat ${i + 1}`} durationInFrames={dur + (cut ? cut.frames : 0)}>
                <BeatScene beat={b} index={i} leadS={(edges[i] - pics[i]) / fps} />
              </TransitionSeries.Sequence>
              {cut ? <TransitionSeries.Transition presentation={presentationFor(cut)} timing={timingFor(cut)} /> : null}
            </React.Fragment>
          );
        })}
      </TransitionSeries>
      {/* captions stay put while pictures change underneath */}
      {beats.map((b, i) => {
        const words = b.words.map((w) => ({ ...w, startMs: w.startMs - b.startMs, endMs: w.endMs - b.startMs }));
        return (
          <Sequence key={`cap${i}`} name={`caption ${i + 1}`} from={edges[i]} durationInFrames={Math.max(1, edges[i + 1] - edges[i])}>
            <Captions words={words} brand={brand} logo={logo} />
          </Sequence>
        );
      })}
      {beats.map((b, i) =>
        b.leak && i > 0 ? (
          <Sequence
            key={`leak${i}`}
            name={`light leak ${i + 1}`}
            from={Math.max(0, Math.round((b.startMs / 1000) * fps) - Math.round(0.5 * fps))}
            durationInFrames={Math.round(1.2 * fps)}
          >
            <LeakOverlay seed={i} />
          </Sequence>
        ) : null,
      )}
      {/* sound design: very quiet, only on the moving cuts (whoosh) and where a new thought starts (chime) */}
      {sfx
        ? cuts.map((c, i) =>
            c.kind === "dissolve" ? null : (
              <Sequence key={`sfx${i}`} name={`sfx ${c.kind}`} from={Math.max(0, pics[i + 1] - 4)} durationInFrames={Math.round(1.6 * fps)}>
                <Audio
                  src={staticFile(["dream", "glow", "focus"].includes(c.kind) ? "sfx/chime.mp3" : "sfx/whoosh.mp3")}
                  volume={["dream", "glow", "focus"].includes(c.kind) ? 0.16 : c.kind === "whip" ? 0.3 : 0.14}
                />
              </Sequence>
            ),
          )
        : null}
      {hook && hook.text ? (
        <Sequence name="hook title" durationInFrames={Math.max(1, Math.round((hook.ms / 1000) * fps))}>
          <HookTitle text={hook.text} />
        </Sequence>
      ) : null}
      {/* the send/save nudge sits on the last spoken seconds; the brand card follows after the last word */}
      {endCta ? (
        <Sequence name="end cta" durationInFrames={Math.max(1, end)}>
          <EndCta text={endCta} />
        </Sequence>
      ) : null}
      {logo === "corner" ? <CornerLogo /> : null}
      {logo === "outro" && !outroMs ? <OutroLogo /> : null}
      {outroMs > 0 ? (
        <Sequence name="brand card" from={Math.max(0, end - Math.round(0.3 * fps))}>
          <BrandCard brand={brand} />
        </Sequence>
      ) : null}
      <Audio src={src} />
    </AbsoluteFill>
  );
};

// End card after the last word: cream wash, logo settles from 92 %, brand name fades in under it.
const BrandCard: React.FC<{ brand: string }> = ({ brand }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const o = interpolate(frame, [0, 0.45 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const t = interpolate(frame, [0.25 * fps, 0.7 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ backgroundColor: `rgba(244,239,230,${0.94 * o})`, justifyContent: "center", alignItems: "center" }}>
      <Img src={staticFile("brand/siroat-eshigi-logo.png")} style={{ height: 360, opacity: o, scale: String(0.92 + 0.08 * o) }} />
      <div style={{ marginTop: 28, fontFamily: sans, fontWeight: 700, fontSize: 44, letterSpacing: 4, color: theme.brand, opacity: t, translate: `0px ${(1 - t) * 12}px` }}>
        {brand}
      </div>
    </AbsoluteFill>
  );
};

const TITLE_GLOW =
  "0 0 12px rgba(252,248,238,1), 0 0 26px rgba(252,248,238,1), 0 0 48px rgba(252,248,238,0.95), 0 0 80px rgba(252,248,238,0.85)";

// Hook title: the first ~3 s tell the viewer what question this reel answers (first frame = the cover too).
// Pops in on frame 0 already readable (no fade from nothing: the thumbnail and the first 0.3 s matter most).
export const HookTitle: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const pop = interpolate(frame, [0, 0.25 * fps], [0.92, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.back(1.4)) });
  const out = interpolate(frame, [durationInFrames - 0.35 * fps, durationInFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: out, pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(246,240,228,0.85) 0%, rgba(246,240,228,0.55) 30%, rgba(246,240,228,0) 45%)" }} />
      <div
        style={{
          position: "absolute",
          top: 250,
          left: 80,
          right: 80,
          textAlign: "center",
          fontFamily: sans,
          fontWeight: 800,
          fontSize: text.length > 42 ? 70 : 82,
          lineHeight: 1.12,
          color: theme.ink,
          textShadow: TITLE_GLOW,
          transform: `scale(${pop})`,
          transformOrigin: "50% 0%",
          textWrap: "balance",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

const GLOW = "drop-shadow(0 0 12px rgba(252,248,238,1)) drop-shadow(0 0 22px rgba(252,248,238,0.9))";

const CornerLogo: React.FC = () => (
  <Img
    src={staticFile("brand/siroat-eshigi-logo.png")}
    style={{ position: "absolute", top: 120, right: 70, height: 130, opacity: 0.9, filter: GLOW }}
  />
);

// Last ~2.4 s: a quiet nudge to send/save. Sends to a friend were the strongest signal of the best reel
// (93 sends, 47 saves vs 3 comments), so the closing line asks for exactly that.
const EndCta: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const start = durationInFrames - Math.round(2.4 * fps);
  if (frame < start) return null;
  const o = interpolate(frame, [start, start + 0.35 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: o, pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top: 250,
          left: 90,
          right: 90,
          textAlign: "center",
          fontFamily: sans,
          fontWeight: 800,
          fontSize: 62,
          lineHeight: 1.15,
          whiteSpace: "pre-line",
          color: theme.ink,
          textShadow: TITLE_GLOW,
          textWrap: "balance",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

const OutroLogo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const start = durationInFrames - Math.round(1.5 * fps);
  const o = interpolate(frame, [start, start + 0.4 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  if (frame < start) return null;
  return (
    <AbsoluteFill style={{ backgroundColor: `rgba(244,239,230,${0.92 * o})`, justifyContent: "center", alignItems: "center" }}>
      <Img src={staticFile("brand/siroat-eshigi-logo.png")} style={{ height: 380, opacity: o }} />
    </AbsoluteFill>
  );
};

// Warm light leak over a cut where a new thought begins (planner sets beat.leak).
// Pure CSS (blurred amber/rose blobs sweeping diagonally, screen-blended) – renders identically everywhere.
export const LeakOverlay: React.FC<{ seed: number }> = ({ seed }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, durationInFrames - 1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const env = Math.sin(Math.PI * p); // 0 → 1 → 0
  const dir = seed % 2 ? 1 : -1;
  const blob = (x: number, y: number, r: number, color: string) => (
    <div
      style={{
        position: "absolute",
        left: x - r,
        top: y - r,
        width: 2 * r,
        height: 2 * r,
        borderRadius: "50%",
        background: `radial-gradient(circle, ${color} 0%, rgba(0,0,0,0) 70%)`,
        filter: "blur(40px)",
      }}
    />
  );
  return (
    <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.9 * env, pointerEvents: "none", overflow: "hidden" }}>
      {blob(540 + dir * (-700 + 1400 * p), 500 + 300 * p, 650, "rgba(255,190,110,0.95)")}
      {blob(540 + dir * (-500 + 1200 * p), 1100 - 200 * p, 520, "rgba(255,140,90,0.7)")}
      {blob(540 + dir * (-900 + 1500 * p), 200 + 500 * p, 420, "rgba(255,235,190,0.9)")}
    </AbsoluteFill>
  );
};
