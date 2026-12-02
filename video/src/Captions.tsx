import React, { useEffect, useState } from "react";
import { measureText } from "@remotion/layout-utils";
import { continueRender, delayRender, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { Word } from "./schema";
import { arabic, fontsReady, isArabic, sans, serif, shownText, theme } from "./theme";

// Reference style (bashar.uz): no box. One line at a time; the whole line is laid out and each
// letter fades in (no blur) in step with the voice, white with a dark outline. Keywords are gold.
// The brand watermark and the caption scrim live in Reel.tsx.
// Emphasis words (planner "highlight") switch to a serif italic, pop gently when spoken and get a
// hand-drawn ochre brush stroke underneath (HyperFrames caption-editorial-emphasis + caption-highlight
// ideas, kept calm: 6 % pop, no bounce). Each new line rises in softly instead of jumping in.
// `words` are relative to the beat start (the parent <Sequence>).

// Caption box: 1080 wide minus the padding (60 left, 120 right for Instagram's like/comment buttons).
export const CAPTION_WIDTH = 1080 - 60 - 120;
const MAX_LINES = 2; // a third line would reach y 1500+ (Instagram's caption, username and buttons)
const GAP = 18; // columnGap between words
const STROKE = 3; // -webkit-text-stroke widens every word a little
const BASE = { fontFamily: sans, fontWeight: 800, fontSize: 64 } as const; // compact (Hybrid Bashar)
const EMPH = { fontFamily: serif, fontWeight: 700, fontSize: 70 } as const;
// a recited hadith / ayah: Amiri, right-to-left, on its own caption line (never mixed with Uzbek words)
const ARAB = { fontFamily: arabic, fontWeight: 700, fontSize: 74 } as const;

// real pixel width of one caption word in its own font (emphasis words: Lora italic 82px)
const wordWidth = (w: Word, scale = 1): number => {
  const f = isArabic(w.text) ? ARAB : w.highlight ? EMPH : BASE;
  const { width } = measureText({
    text: w.text,
    fontFamily: f.fontFamily,
    fontWeight: f.fontWeight,
    fontSize: f.fontSize * scale,
    additionalStyles: w.highlight && !isArabic(w.text) ? { fontStyle: "italic" } : undefined,
  });
  return width + 2 * STROKE * scale;
};

// how many centered lines flex-wrap makes of these words inside the caption box
const lineCount = (words: Word[], scale = 1): number => {
  let lines = 1;
  let x = 0;
  for (const w of words) {
    const ww = wordWidth(w, scale);
    if (x > 0 && x + GAP * scale + ww > CAPTION_WIDTH) {
      lines += 1;
      x = ww;
    } else {
      x += (x > 0 ? GAP * scale : 0) + ww;
    }
  }
  return lines;
};

// chunk the words into caption pages that wrap into at most MAX_LINES lines at the real font widths
export const toLines = (words: Word[]): Word[][] => {
  const pages: Word[][] = [];
  let cur: Word[] = [];
  for (const w of words) {
    // Arabic and Uzbek words never share a page: the right-to-left line stays intact
    const scriptChange = cur.length > 0 && isArabic(w.text) !== isArabic(cur[0].text);
    // never break right after a Whisper sub-token that ends with "-"
    if (scriptChange || (cur.length && lineCount([...cur, w]) > MAX_LINES && !cur[cur.length - 1].text.endsWith("-"))) {
      pages.push(cur);
      cur = [];
    }
    cur.push(w);
  }
  if (cur.length) pages.push(cur);
  return pages;
};

// a page that still does not fit (one very long word) is scaled down until it does
export const pageScale = (page: Word[]): number => {
  let scale = 1;
  while (scale > 0.5 && (lineCount(page, scale) > MAX_LINES || page.some((w) => wordWidth(w, scale) > CAPTION_WIDTH))) {
    scale -= 0.05;
  }
  return scale;
};

// dark outline (-webkit-text-stroke, painted behind the fill) + soft dark shadow: readable on any picture
const GLOW = "0 4px 14px rgba(10,20,16,0.7), 0 0 4px rgba(10,20,16,0.9)";
const OUTLINE = { WebkitTextStroke: `3px ${theme.outline}`, paintOrder: "stroke fill" } as const;

const LOGO_GLOW = "drop-shadow(0 0 12px rgba(252,248,238,1)) drop-shadow(0 0 22px rgba(252,248,238,0.9))";

export const Captions: React.FC<{ words: Word[]; brand?: string; logo?: string }> = ({ words: raw, logo }) => {
  const words = raw.map((w) => ({ ...w, text: shownText(w.text) })).filter((w) => w.text);
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ready = useFontsReady();
  const ms = (frame / fps) * 1000;
  if (!words.length || !ready) return null;

  const lines = toLines(words);
  // the line that contains the latest started word (first line before anything is spoken)
  let li = 0;
  lines.forEach((ln, i) => {
    if (ln[0].startMs - 150 <= ms) li = i;
  });
  const line = lines[li];
  const scale = pageScale(line);
  const rtl = isArabic(line[0].text);
  // soft rise-in of each new line (waterfall entry, small travel)
  const lineAt = line[0].startMs - 150;
  const rise = interpolate(ms, [lineAt, lineAt + 220], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const clampE = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

  return (
    <div
      style={{
        position: "absolute",
        // y 1500+ is covered by Instagram's caption, username and buttons: keep the line above it
        top: 1180,
        left: 0,
        right: 0,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <div
        dir={rtl ? "rtl" : "ltr"}
        lang={rtl ? "ar" : "uz"}
        style={{
          display: "flex",
          justifyContent: "center",
          columnGap: GAP * scale,
          fontFamily: rtl ? arabic : sans,
          fontWeight: rtl ? 700 : 800,
          fontSize: (rtl ? ARAB.fontSize : BASE.fontSize) * scale,
          lineHeight: rtl ? 1.6 : 1.18,
          flexWrap: "wrap", // a page measured to wrap into at most 2 centered lines
          rowGap: 4,
          textAlign: "center",
          hyphens: "none",
          wordBreak: "keep-all",
          overflowWrap: "normal",
          alignItems: "baseline",
          padding: "0 120px 0 60px", // right side: Instagram's like/comment buttons
          opacity: 0.85 + 0.15 * rise,
          transform: `translateY(${(1 - rise) * 14}px)`,
        }}
      >
        {line.map((w, i) => {
          if (rtl) {
            // Arabic letters join: the word appears whole (a span per letter would break the shaping)
            const t = interpolate(ms, [w.startMs - 60, w.startMs + 120], [0, 1], clampE);
            return (
              <span key={i} style={{ color: theme.ink, textShadow: GLOW, whiteSpace: "nowrap", opacity: 0.85 + 0.15 * t, ...OUTLINE }}>
                {w.text}
              </span>
            );
          }
          // letter by letter: the word's letters are spread over its spoken span, so the text
          // "types" in step with the voice; each letter fades in within ~45 ms
          const chars = Array.from(w.text);
          // the eye must never wait for the ear: start 120 ms early and finish typing the word within
          // its first ~40 % (max 35 ms per letter), so text always leads the voice slightly
          // letter-for-letter with the voice: the letters are spread over the word's whole spoken span
          // (Whisper sometimes stretches a word's end into the following pause: cap at ~110 ms per letter)
          const span = Math.min(Math.max(80, w.endMs - w.startMs), chars.length * 110);
          const per = (span * 0.92) / chars.length;
          return (
            <Word key={i} hl={!!w.highlight} scale={scale} pop={interpolate(ms, [w.startMs - 60, w.startMs + 260], [0, 1], { ...clampE, easing: Easing.out(Easing.back(1.6)) })}
              stroke={interpolate(ms, [w.startMs + 60, w.startMs + 420], [0, 1], { ...clampE, easing: Easing.out(Easing.cubic) })}>
              {chars.map((c, k) => {
                const at = w.startMs - 30 + k * per; // 30 ms lead: the eye catches up with the ear
                const t = interpolate(ms, [at, at + 45], [0, 1], clampE);
                return (
                  <span key={k} style={{ opacity: 0.85 + 0.15 * t }}>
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
    </div>
  );
};

// One caption word. Emphasis words: serif italic, ochre, a gentle scale pop when spoken and a
// brush stroke drawn left → right under them.
const Word: React.FC<{ hl: boolean; scale: number; pop: number; stroke: number; children: React.ReactNode }> = ({ hl, scale: fs, pop, stroke, children }) => {
  if (!hl) return <span style={{ color: theme.ink, textShadow: GLOW, whiteSpace: "nowrap", ...OUTLINE }}>{children}</span>;
  const scale = 0.94 + 0.06 * pop;
  return (
    <span
      style={{
        position: "relative",
        display: "inline-block",
        whiteSpace: "nowrap",
        fontFamily: serif,
        fontStyle: "italic",
        fontWeight: 700,
        fontSize: EMPH.fontSize * fs,
        color: theme.highlight,
        textShadow: GLOW,
        ...OUTLINE,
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
          background: "rgba(242,201,125,0.38)",
          transform: `scaleX(${stroke}) rotate(-1.2deg)`,
          transformOrigin: "0% 50%",
          zIndex: -1,
        }}
      />
      {children}
    </span>
  );
};

// measureText is only exact once Inter / Lora are loaded: hold the frame until then
const useFontsReady = (): boolean => {
  const [ready, setReady] = useState(false);
  const [handle] = useState(() => delayRender("caption fonts"));
  useEffect(() => {
    fontsReady.then(
      () => {
        setReady(true);
        continueRender(handle);
      },
      () => {
        setReady(true); // a missing font must not hang the render: fallback-font widths
        continueRender(handle);
      },
    );
  }, [handle]);
  return ready;
};
