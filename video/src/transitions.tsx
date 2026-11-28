import { Easing } from "remotion";
import { linearTiming, type TransitionPresentation } from "@remotion/transitions";
import type { Beat } from "./schema";

// How a cut between two illustrations is dressed (motion-doctrine / cut-the-curve rules, plus the
// HyperFrames dissolve & light catalogs):
//  * Z sign must match across a cut: zoom-in → zoom-in gets a forward zoom-through (both sides GROW),
//    zoom-out → zoom-out an inverse zoom-through (both sides SHRINK); mixed directions get a soft dissolve.
//  * a new thought (planner's leak mark): alternately a warm overexposure "glow" or a rack-focus pull.
//  * the swap happens at peak blur / brightness, so the eye never sees two pictures fighting.
//  * never the same transition twice in a row; nothing longer than half of either picture.
export type Cut = {
  kind: "dissolve" | "push" | "pull" | "dream" | "glow" | "focus" | "whip";
  frames: number;
  dir?: "from-left" | "from-right";
};

export const planCuts = (beats: Beat[], fps: number): Cut[] => {
  const cuts: Cut[] = [];
  let last = "";
  let newThought = 0;
  const f = (s: number) => Math.round(s * fps);
  let sinceWhip = 99;
  for (let i = 1; i < beats.length; i++) {
    const prev = beats[i - 1];
    const cur = beats[i];
    const short = Math.min(prev.endMs - prev.startMs, cur.endMs - cur.startMs) / 1000;
    let c: Cut;
    sinceWhip++;
    if (cur.leak) {
      const k = newThought++ % 3;
      c = k === 0 ? { kind: "glow", frames: f(0.25) } : k === 1 ? { kind: "focus", frames: f(0.25) } : { kind: "dream", frames: f(0.25) };
    } else if ((cur.emph ?? 0) >= 0.7 && sinceWhip >= 4 && short >= 1.2) {
      // the speaker hits a word hard: a quick motion-blurred whip lands the new picture on the accent.
      // Rare on purpose (every 4th cut at most) – a sliding picture otherwise reads as drift.
      c = { kind: "whip", frames: f(0.2), dir: i % 2 ? "from-right" : "from-left" };
      sinceWhip = 0;
    } else if (prev.motion === "zoomIn" && cur.motion === "zoomIn") {
      c = { kind: "push", frames: f(0.25) };
    } else if (prev.motion === "zoomOut" && cur.motion === "zoomOut") {
      c = { kind: "pull", frames: f(0.25) };
    } else {
      c = { kind: "dissolve", frames: f(0.25) };
    }
    if (c.kind === last && !cur.leak && c.kind !== "whip") c = { kind: "dissolve", frames: f(0.25) };
    if (c.kind === last && c.kind === "dissolve") c = { kind: "focus", frames: f(0.25) };
    c.frames = Math.max(4, Math.min(c.frames, Math.floor((short * fps) / 2)));
    cuts.push(c);
    last = c.kind;
  }
  return cuts;
};

// Where each picture starts. The cut is pulled back into the breath before the phrase,
// so the new picture is already settling when the word is spoken (swap lands near the word start).
export const pictureStarts = (beats: Beat[], cuts: Cut[], edges: number[], fps: number): number[] => {
  const starts = [0];
  for (let i = 1; i < beats.length; i++) {
    const prev = beats[i - 1];
    const lastWord = prev.words[prev.words.length - 1];
    const gapMs = lastWord ? Math.max(0, beats[i].startMs - lastWord.endMs) : 0;
    const gapF = Math.floor((gapMs / 1000) * fps);
    const lead = Math.min(gapF, Math.round(cuts[i - 1].frames * 0.6));
    // keep every picture on screen at least its own transition + a few frames
    // the first cut never starts before ~0.4 s: frame 0 is always a clean, fully readable picture
    const min = starts[i - 1] + (i > 1 ? cuts[i - 2].frames : 0) + (i > 1 ? 4 : Math.round(0.4 * fps));
    starts.push(Math.max(min, edges[i] - lead));
  }
  return starts;
};

const easeInOut = Easing.bezier(0.45, 0, 0.2, 1);

// the swap-at-peak transitions are driven linearly; each side shapes its own curve
export const timingFor = (c: Cut) =>
  linearTiming({ durationInFrames: c.frames, easing: c.kind === "dissolve" || c.kind === "dream" ? easeInOut : Easing.linear });

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const presentationFor = (c: Cut): TransitionPresentation<any> => {
  switch (c.kind) {
    case "push":
      return zoomThrough(1);
    case "pull":
      return zoomThrough(-1);
    case "dream":
      return dreamDissolve();
    case "glow":
      return glow();
    case "focus":
      return rackFocus();
    case "whip":
      return whip(c.dir ?? "from-right");
    default:
      return softDissolve();
  }
};

type P = TransitionPresentation<Record<string, never>>;
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const inQuart = (x: number) => x ** 4;
const outExpo = (x: number) => (x >= 1 ? 1 : 1 - 2 ** (-10 * x));
const SWAP = 0.4; // fraction of the transition where the pictures swap

// Zoom-through (dir 1) / inverse zoom-through (dir -1), velocity-matched: the outgoing picture
// accelerates along Z and blurs to 18px; at peak blur the incoming one takes over, still moving the
// same way, and settles with expo.out. Scales stay ≥ ~1 overall because pictures sit on a 1.06 base.
const zoomThrough = (dir: 1 | -1): P => ({
  component: ({ children, presentationDirection, presentationProgress: p }) => {
    let style: React.CSSProperties;
    if (presentationDirection === "exiting") {
      const e = inQuart(clamp01(p / SWAP));
      style =
        p < SWAP
          ? { transform: `scale(${1 + dir * (dir > 0 ? 0.15 : 0.05) * e})`, filter: `blur(${18 * e}px)`, opacity: 1 - 0.6 * (p / SWAP) }
          : { opacity: 0 };
    } else {
      const e = outExpo(clamp01((p - SWAP) / (1 - SWAP)));
      const from = dir > 0 ? 0.95 : 1.12;
      style =
        p < SWAP
          ? { opacity: 0 }
          : { transform: `scale(${from + (1 - from) * e})`, filter: e < 0.99 ? `blur(${18 * (1 - e)}px)` : undefined, opacity: 0.4 + 0.6 * e };
    }
    return <div style={{ position: "absolute", inset: 0, ...style }}>{children}</div>;
  },
  props: {},
});

// Rack focus (HyperFrames "focus pull"): outgoing stays opaque and defocuses, hard swap at peak blur,
// incoming pulls back into focus with a little lens breathing.
const rackFocus = (): P => ({
  component: ({ children, presentationDirection, presentationProgress: p }) => {
    let style: React.CSSProperties;
    if (presentationDirection === "exiting") {
      const e = clamp01(p / 0.45) ** 2;
      style = p < 0.45 ? { filter: `blur(${12 * e}px)`, transform: `scale(${1 + 0.03 * e})` } : { opacity: 0 };
    } else {
      const e = 1 - (1 - clamp01((p - 0.45) / 0.55)) ** 2;
      style = p < 0.45 ? { opacity: 0 } : { filter: e < 0.99 ? `blur(${12 * (1 - e)}px)` : undefined, transform: `scale(${1.03 - 0.03 * e})` };
    }
    return <div style={{ position: "absolute", inset: 0, ...style }}>{children}</div>;
  },
  props: {},
});

// Warm overexposure (HyperFrames "light" catalog): the picture burns up to cream paper light,
// the swap hides in the brightest frame, and the new picture develops out of it.
const glow = (): P => ({
  component: ({ children, presentationDirection, presentationProgress: p }) => {
    const peak = 0.45;
    if (presentationDirection === "exiting") {
      const e = clamp01(p / peak) ** 2;
      return (
        <div style={{ position: "absolute", inset: 0, opacity: p < peak ? 1 : 0, filter: `brightness(${1 + 1.6 * e}) saturate(${1 - 0.4 * e})`, transform: `scale(${1 + 0.05 * e})` }}>
          {children}
          <div style={{ position: "absolute", inset: 0, background: "#fbf6ec", opacity: 0.85 * e }} />
        </div>
      );
    }
    const e = 1 - (1 - clamp01((p - peak) / (1 - peak))) ** 3;
    return (
      <div style={{ position: "absolute", inset: 0, opacity: p < peak ? 0 : 1, filter: e < 0.99 ? `brightness(${2.6 - 1.6 * e}) saturate(${0.6 + 0.4 * e})` : undefined }}>
        {children}
        <div style={{ position: "absolute", inset: 0, background: "#fbf6ec", opacity: 0.85 * (1 - e) }} />
      </div>
    );
  },
  props: {},
});

// Blur crossfade: a dissolve where both pictures soften slightly in the middle (reads as one move).
const softDissolve = (): P => ({
  component: ({ children, presentationDirection, presentationProgress: p }) => {
    const b = 5 * Math.sin(Math.PI * p);
    const style: React.CSSProperties =
      presentationDirection === "exiting" ? { opacity: 1 - p, filter: b > 0.3 ? `blur(${b}px)` : undefined } : { opacity: p, filter: b > 0.3 ? `blur(${b}px)` : undefined };
    return <div style={{ position: "absolute", inset: 0, ...style }}>{children}</div>;
  },
  props: {},
});

// Slow, warm dissolve with a soft glow – the third new-thought variant.
const dreamDissolve = (): P => ({
  component: ({ children, presentationDirection, presentationProgress: p }) => {
    const style: React.CSSProperties =
      presentationDirection === "exiting"
        ? { opacity: 1 - p, filter: `brightness(${1 + 0.35 * p}) blur(${4 * p}px)`, transform: `scale(${1 + 0.05 * p})` }
        : p < 0.98
          ? { opacity: p, filter: `brightness(${1.35 - 0.35 * p}) blur(${4 * (1 - p)}px)`, transform: `scale(${1.05 - 0.05 * p})` }
          : {};
    return <div style={{ position: "absolute", inset: 0, ...style }}>{children}</div>;
  },
  props: {},
});

// Whip pan (only on a strong vocal accent, see planCuts): both pictures travel together; the motion blur
// exists only mid-move (peaks at the swap, exactly 0 at both ends).
const whip = (dir: "from-left" | "from-right"): P => ({
  component: ({ children, presentationDirection, presentationProgress }) => {
    const p = presentationProgress;
    const blur = 14 * Math.sin(Math.PI * p);
    const sign = dir === "from-left" ? -1 : 1;
    const offset = presentationDirection === "exiting" ? -sign * 100 * p : sign * 100 * (1 - p);
    return (
      <div style={{ position: "absolute", inset: 0, transform: `translateX(${offset}%)`, filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>
        {children}
      </div>
    );
  },
  props: {},
});
