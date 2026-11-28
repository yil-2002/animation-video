import React from "react";
import { Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { Word } from "./schema";
import { sans, serif, theme } from "./theme";

// Reference style (bashar.uz): no box. One line at a time; the whole line is laid out,
// letters not spoken yet are blurred and faint, each spoken letter becomes sharp deep green
// with a soft cream glow hugging the letters. Keywords are ochre. Brand line underneath.
// Emphasis words (planner "highlight") switch to a serif italic, pop gently when spoken and get a
// hand-drawn ochre brush stroke underneath (HyperFrames caption-editorial-emphasis + caption-highlight
// ideas, kept calm: 6 % pop, no bounce). Each new line rises in softly instead of jumping in.
// `words` are relative to the beat start (the parent <Sequence>).

const MAX_CHARS = 20; // ~ one line at 66px Inter ExtraBold inside the Instagram safe width

const toLines = (words: Word[]): Word[][] => {
  const lines: Word[][] = [];
  let cur: Word[] = [];
  let len = 0;
  for (const w of words) {
    const add = (cur.length ? 1 : 0) + w.text.length;
    if (cur.length && len + add > MAX_CHARS) {
      lines.push(cur);
      cur = [];
      len = 0;
    }
    cur.push(w);
    len += (cur.length > 1 ? 1 : 0) + w.text.length;
  }
  if (cur.length) lines.push(cur);
  return lines;
};

const GLOW =
  "0 0 10px rgba(252,248,238,1), 0 0 22px rgba(252,248,238,1), 0 0 40px rgba(252,248,238,0.95), 0 0 70px rgba(252,248,238,0.8)";

const LOGO_GLOW = "drop-shadow(0 0 12px rgba(252,248,238,1)) drop-shadow(0 0 22px rgba(252,248,238,0.9))";

export const Captions: React.FC<{ words: Word[]; brand: string; logo?: string }> = ({ words, brand, logo }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ms = (frame / fps) * 1000;
  if (!words.length) return null;

  const lines = toLines(words);
  // the line that contains the latest started word (first line before anything is spoken)
  let li = 0;
  lines.forEach((ln, i) => {
    if (ln[0].startMs - 150 <= ms) li = i;
  });
  const line = lines[li];
  // soft rise-in of each new line (waterfall entry, small travel)
  const lineAt = line[0].startMs - 150;
  const rise = interpolate(ms, [lineAt, lineAt + 220], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const clampE = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

  return (
    <div
      style={{
        position: "absolute",
        // y 1500+ is covered by Instagram's caption, username and buttons: keep the line above it
        top: 1250,
        left: 0,
        right: 0,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "center",
          columnGap: 16,
          fontFamily: sans,
          fontWeight: 800,
          fontSize: 66,
          lineHeight: 1.2,
          whiteSpace: "nowrap",
          alignItems: "baseline",
          padding: "0 110px 0 70px", // right side: Instagram's like/comment buttons
          opacity: 0.2 + 0.8 * rise,
          transform: `translateY(${(1 - rise) * 18}px)`,
        }}
      >
        {line.map((w, i) => {
          // letter by letter: the word's letters are spread over its spoken span, so the text
          // "types" in step with the voice; each letter sharpens from a soft blur in ~70 ms
          const chars = Array.from(w.text);
          // the eye must never wait for the ear: start 120 ms early and finish typing the word within
          // its first ~40 % (max 35 ms per letter), so text always leads the voice slightly
          // letter-for-letter with the voice: the letters are spread over the word's whole spoken span
          // (Whisper sometimes stretches a word's end into the following pause: cap at ~110 ms per letter)
          const span = Math.min(Math.max(80, w.endMs - w.startMs), chars.length * 110);
          const per = (span * 0.92) / chars.length;
          return (
            <Word key={i} hl={!!w.highlight} pop={interpolate(ms, [w.startMs - 60, w.startMs + 260], [0, 1], { ...clampE, easing: Easing.out(Easing.back(1.6)) })}
              stroke={interpolate(ms, [w.startMs + 60, w.startMs + 420], [0, 1], { ...clampE, easing: Easing.out(Easing.cubic) })}>
              {chars.map((c, k) => {
                const at = w.startMs - 30 + k * per; // 30 ms lead: the eye catches up with the ear
                const t = interpolate(ms, [at, at + 45], [0, 1], clampE);
                return (
                  <span key={k} style={{ opacity: 0.5 + 0.5 * t, filter: t < 1 ? `blur(${(1 - t) * 1.5}px)` : undefined }}>
                    {c}
                  </span>
                );
              })}
            </Word>
          );
        })}
      </div>
      {logo === "under" ? (
        <Img src={staticFile("brand/siroat-eshigi-logo.png")} style={{ height: 96, marginTop: 20, filter: LOGO_GLOW }} />
      ) : null}
      {/* watermark exactly like the reference: small, regular weight, plain deep green, no glow */}
      <div
        style={{
          position: logo === "under" ? "relative" : "absolute",
          top: logo === "under" ? 10 : 150,
          fontFamily: sans,
          fontWeight: 500,
          fontSize: 28,
          color: theme.brand,
          opacity: 0.9,
        }}
      >
        {brand}
      </div>
    </div>
  );
};

// One caption word. Emphasis words: serif italic, ochre, a gentle scale pop when spoken and a
// brush stroke drawn left → right under them.
const Word: React.FC<{ hl: boolean; pop: number; stroke: number; children: React.ReactNode }> = ({ hl, pop, stroke, children }) => {
  if (!hl) return <span style={{ color: theme.ink, textShadow: GLOW }}>{children}</span>;
  const scale = 0.94 + 0.06 * pop;
  return (
    <span
      style={{
        position: "relative",
        display: "inline-block",
        fontFamily: serif,
        fontStyle: "italic",
        fontWeight: 700,
        fontSize: 74,
        color: theme.highlight,
        textShadow: GLOW,
        transform: `scale(${scale})`,
        transformOrigin: "50% 70%",
      }}
    >
      <span
        style={{
          position: "absolute",
          left: -6,
          right: -6,
          bottom: 4,
          height: 12,
          borderRadius: 8,
          background: "rgba(180,138,82,0.45)",
          transform: `scaleX(${stroke}) rotate(-1.2deg)`,
          transformOrigin: "0% 50%",
          zIndex: -1,
        }}
      />
      {children}
    </span>
  );
};
