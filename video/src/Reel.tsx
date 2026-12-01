import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Img, Sequence, Solid, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { sans, theme } from "./theme";
import { TransitionSeries } from "@remotion/transitions";
import { lightLeak } from "@remotion/effects/light-leak";
import { Captions } from "./Captions";
import { pictureStarts, planCuts, presentationFor, timingFor } from "./transitions";
import { BeatScene } from "./scenes";
import type { ReelProps } from "./schema";

// logo placement: "corner" = top-right badge for the whole video, "under" = big logo above the watermark.
// No outro card (2026-11-30): the reel ends on its last picture with the CTA and loops; "outro" and outroMs
// from old props are ignored.
export const Reel: React.FC<ReelProps> = ({ audioSrc, brand, beats: rawBeats, logo = "none", hook, endCta, sfx = false }) => {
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
  pics.push(Math.max(end, durationInFrames));
  // a light leak marks a new thought (planner beat.leak): it replaces the transition at that cut and plays as a
  // <TransitionSeries.Overlay> over the cut point (an overlay does not shorten the timeline)
  const leakAt = (i: number) => i + 1 < beats.length && !!beats[i + 1].leak;
  return (
    <AbsoluteFill style={{ backgroundColor: "#e9dfcc" }}>
      {/* pictures: each one is extended by the transition that follows it, so the next picture
          still starts exactly when its phrase starts and the whole video keeps the audio length */}
      <TransitionSeries>
        {beats.map((b, i) => {
          const dur = Math.max(1, pics[i + 1] - pics[i]);
          const leak = leakAt(i);
          const cut = leak ? null : cuts[i];
          // centred on the cut: half of it in each neighbouring picture, never longer than either of them
          const leakFrames = leak
            ? Math.max(2, 2 * Math.floor(Math.min(Math.round(1.2 * fps), dur, Math.max(1, pics[i + 2] - pics[i + 1])) / 2))
            : 0;
          return (
            <React.Fragment key={i}>
              <TransitionSeries.Sequence name={`beat ${i + 1}`} durationInFrames={dur + (cut ? cut.frames : 0)}>
                <BeatScene beat={b} index={i} leadS={(edges[i] - pics[i]) / fps} />
              </TransitionSeries.Sequence>
              {cut ? <TransitionSeries.Transition presentation={presentationFor(cut)} timing={timingFor(cut)} /> : null}
              {leak ? (
                <TransitionSeries.Overlay durationInFrames={leakFrames}>
                  <LightLeakOverlay seed={i} />
                </TransitionSeries.Overlay>
              ) : null}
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
      {/* sound design: very quiet, only on the moving cuts (whoosh) and where a new thought starts (chime) */}
      {sfx
        ? cuts.map((c, i) =>
            !c || (c.kind === "dissolve" && !leakAt(i)) ? null : (
              <Sequence key={`sfx${i}`} name={`sfx ${c.kind}`} from={Math.max(0, pics[i + 1] - 4)} durationInFrames={Math.round(1.6 * fps)}>
                <Audio
                  src={staticFile(leakAt(i) || ["dream", "glow", "focus"].includes(c.kind) ? "sfx/chime.mp3" : "sfx/whoosh.mp3")}
                  volume={leakAt(i) || ["dream", "glow", "focus"].includes(c.kind) ? 0.16 : c.kind === "whip" ? 0.3 : 0.14}
                />
              </Sequence>
            ),
          )
        : null}
      {/* watermark: top, centred, never in the caption zone; it stays to the last frame (no brand card) */}
      {brand ? (
        <Sequence name="watermark" durationInFrames={Math.max(1, durationInFrames)}>
          <div
            style={{
              position: "absolute",
              top: 185, // below the Instagram profile name + audio row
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
      {/* the send/save nudge sits on the last spoken seconds and stay to the last frame (the reel loops) */}
      {endCta ? (
        <Sequence name="end cta" durationInFrames={Math.max(1, durationInFrames)}>
          <EndCta text={endCta} />
        </Sequence>
      ) : null}
      {logo === "corner" ? <CornerLogo /> : null}
      <Audio src={src} />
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

// Warm light leak over a cut where a new thought begins (planner sets beat.leak): @remotion/effects lightLeak()
// (WebGL2, works with --gl=swangle) instead of full-screen CSS blur + mix-blend-mode, which was the slowest frame
// in headless Chrome.
export const LightLeakOverlay: React.FC<{ seed: number }> = ({ seed }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, width, height } = useVideoConfig();
  return (
    <Solid
      width={width}
      height={height}
      style={{ opacity: 0.65 }} // the calm watercolour reels: a soft warm glow, not a full yellow flash
      effects={[
        lightLeak({
          seed,
          progress: interpolate(frame, [0, durationInFrames - 1], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
        }),
      ]}
    />
  );
};
