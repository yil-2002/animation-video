import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { sans, theme } from "./theme";
import { TransitionSeries } from "@remotion/transitions";
import { Captions } from "./Captions";
import { pictureStarts, planCuts, presentationFor, timingFor } from "./transitions";
import { BeatScene } from "./scenes";
import type { ReelProps } from "./schema";

// logo placement: "corner" = top-right badge for the whole video, "under" = big logo above the watermark,
// "outro" = logo card on the last 1.5 s
export const Reel: React.FC<ReelProps> = ({ audioSrc, brand, beats: rawBeats, logo = "none", hook, endCta, outroMs = 0, sfx = false }) => {
  const { fps, durationInFrames } = useVideoConfig();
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
  // the last picture runs to the very last frame: no empty (cream) frame at the end, the reel loops cleanly
  pics.push(outroMs > 0 ? end : Math.max(end, durationInFrames));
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
      {/* constant soft scrim behind the caption zone (y 1040-1520), only while captions are shown */}
      <Sequence name="caption scrim" durationInFrames={Math.max(1, end)}>
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          <div style={{ position: "absolute", top: 1040, left: 0, right: 0, height: 480, background: "linear-gradient(180deg, rgba(8,12,10,0) 0%, rgba(8,12,10,0.62) 50%, rgba(8,12,10,0) 100%)" }} />
        </AbsoluteFill>
      </Sequence>
      {/* captions stay put while pictures change underneath */}
      {beats.map((b, i) => {
        const words = b.words.map((w) => ({ ...w, startMs: w.startMs - b.startMs, endMs: w.endMs - b.startMs }));
        return (
          <Sequence key={`cap${i}`} name={`caption ${i + 1}`} from={edges[i]} durationInFrames={Math.max(1, edges[i + 1] - edges[i])}>
            <Captions words={words} logo={logo} />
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
      {/* watermark: top, centred, never in the caption zone; the brand card replaces it at the end */}
      {brand ? (
        <Sequence name="watermark" durationInFrames={Math.max(1, outroMs > 0 ? end - Math.round(0.3 * fps) : end)}>
          <div
            style={{
              position: "absolute",
              top: 120,
              left: 0,
              right: 0,
              textAlign: "center",
              fontFamily: sans,
              fontWeight: 600,
              fontSize: 26,
              letterSpacing: 4,
              color: "#FFFFFF",
              // readable on a pale sky too: a crisp dark drop shadow + a thin dark outline (user audit 2026-11-29)
              opacity: 0.72,
              textShadow: "2px 2px 0 rgba(0,0,0,0.65), 0 0 6px rgba(0,0,0,0.45)",
              WebkitTextStroke: "1px rgba(0,0,0,0.4)",
              pointerEvents: "none",
            }}
          >
            {brand}
          </div>
        </Sequence>
      ) : null}
      {hook && hook.text ? (
        <Sequence name="hook title" durationInFrames={Math.max(1, Math.min(Math.round((hook.ms / 1000) * fps), Math.max(Math.round(fps), pics[1])))}>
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

// End mark after the last word: no curtain (the last picture stays visible so the reel loops cleanly);
// just the small logo + brand name over a soft dark scrim at the bottom.
const BrandCard: React.FC<{ brand: string }> = ({ brand }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const o = interpolate(frame, [0, 0.3 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: o }}>
      <div style={{ position: "absolute", left: 0, right: 0, top: 120, display: "flex", flexDirection: "column", alignItems: "center" }}>
        <Img src={staticFile("brand/siroat-eshigi-logo.png")} style={{ height: 110, filter: "drop-shadow(0 0 10px rgba(10,18,15,0.6))" }} />
        <div style={{ marginTop: 8, fontFamily: sans, fontWeight: 700, fontSize: 30, letterSpacing: 3, color: "#FFFFFF", textShadow: TITLE_SHADOW }}>{brand}</div>
      </div>
    </AbsoluteFill>
  );
};

const TITLE_SHADOW = "0 4px 16px rgba(10,20,16,0.75), 0 0 4px rgba(10,20,16,0.9)";
const TITLE_STROKE = { WebkitTextStroke: `3px ${theme.outline}`, paintOrder: "stroke fill" } as const;

// first line / words in gold: the planner's highlight is not passed to the hook, so the last 1-2 words
// of the title (usually the question's key) are gold. Whitespace-safe, keeps the original text.
const goldTail = (text: string) => {
  const parts = text.split(/(\s+)/);
  const words = parts.map((p, i) => [p, i] as const).filter(([p]) => p.trim());
  const n = words.length >= 5 ? 2 : words.length >= 2 ? 1 : 0;
  const gold = new Set(words.slice(words.length - n).map(([, i]) => i));
  return parts.map((p, i) => (gold.has(i) ? <span key={i} style={{ color: "#FFD54F" }}>{p}</span> : p));
};

// Hook title: the first ~3 s tell the viewer what question this reel answers (first frame = the cover too).
// Fully visible on frame 0 (no entry animation): the thumbnail and the first 0.3 s matter most.
export const HookTitle: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const out = interpolate(frame, [durationInFrames - Math.round(0.15 * fps), durationInFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: out, pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(10,18,15,0.72) 0%, rgba(10,18,15,0.5) 30%, rgba(10,18,15,0) 48%)" }} />
      <div
        style={{
          position: "absolute",
          top: 230,
          left: 70,
          right: 70,
          textAlign: "center",
          fontFamily: sans,
          fontWeight: 800,
          fontSize: text.length > 60 ? 74 : 86,
          lineHeight: 1.12,
          color: "#FFFFFF",
          textShadow: TITLE_SHADOW,
          textWrap: "balance",
          ...TITLE_STROKE,
        }}
      >
        {goldTail(text)}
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

// Last ~3 s: a nudge to send/save as a high-contrast pill over the last picture (no curtain, loop-friendly).
// Sends to a friend were the strongest signal of the best reel (93 sends, 47 saves vs 3 comments).
const EndCta: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const start = durationInFrames - Math.round(3 * fps);
  if (frame < start) return null;
  const o = interpolate(frame, [start, start + 0.25 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: o, pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top: 330,
          left: 90,
          right: 90,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            textAlign: "center",
            fontFamily: sans,
            fontWeight: 800,
            fontSize: 54,
            lineHeight: 1.18,
            whiteSpace: "pre-line",
            color: "#FFFFFF",
            background: "rgba(10,18,15,0.78)",
            border: "3px solid #FFD54F",
            borderRadius: 56,
            padding: "26px 52px",
            boxShadow: "0 8px 30px rgba(0,0,0,0.35)",
            textWrap: "balance",
          }}
        >
          {text}
        </div>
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
