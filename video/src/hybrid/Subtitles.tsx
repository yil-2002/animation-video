// bashar.uz-style captions: one sentence (max 2 lines) at a time, centred in the lower part (y 74-78 %), no box,
// no stroke. Every word of the sentence is in place from the start (nothing reflows); a word not yet spoken is
// dim and soft (opacity 0.42, blur 3.5 px) and turns sharp in ~6 frames when it is spoken. The planner's key
// words turn warm peach-gold (#E6A57E) with a faint glow. Sentences enter in 6 frames (fade + 8 px rise) and
// leave in 6 frames (fade + blur + 6 px rise); a 1.2 s+ silence or the visual breath leaves the screen empty.
import React, { useEffect, useState } from "react";
import { measureText } from "@remotion/layout-utils";
import { AbsoluteFill, Sequence, continueRender, delayRender, interpolate, interpolateColors, useCurrentFrame, useVideoConfig } from "remotion";
import type { Word } from "../schema";
import { arabic, fontsReady, isArabic, sans } from "../theme";

export const SUB = {
  top: 1421, // 74 % of 1920
  width: 740,
  fontSize: 48,
  lineHeight: 1.24,
  gap: 13, // space between words (px)
  maxLines: 2,
  dim: 0.42,
  blur: 3.5,
  peach: "#E6A57E",
  silenceMs: 1200,
  leadMs: 150,
  tailMs: 400,
  fade: 6, // frames
};
const SHADOW = "0 4px 16px rgba(0,0,0,0.55)";
const GLOW = "0 0 18px rgba(230,165,126,0.35), 0 4px 16px rgba(0,0,0,0.55)";
const ARAB = { fontFamily: arabic, fontWeight: 700, fontSize: 56 } as const;
const LATN = { fontFamily: sans, fontWeight: 800, fontSize: SUB.fontSize } as const;
const SENT_END = /[.!?…]["»)]?$/;
// determiners never end a line or a card alone ("...koʻrsa, bir" / "kunlik ovqati"): they stay with the next word
const DETERMINER = /^(bir|bu|har|oʻsha|o'sha|o‘sha|shu|u|ana|mana|hech|barcha|butun|qaysi|qanday|birorta)$/i;
const isDet = (w: Word) => DETERMINER.test(w.text.replace(/[«"(]/g, ""));

// layout units: a determiner and the word after it are laid out (and wrapped) together
const units = (ws: Word[]): Word[][] => {
  const out: Word[][] = [];
  for (let i = 0; i < ws.length; i++) {
    if (isDet(ws[i]) && i + 1 < ws.length && !isArabic(ws[i + 1].text)) {
      out.push([ws[i], ws[i + 1]]);
      i += 1;
    } else {
      out.push([ws[i]]);
    }
  }
  return out;
};

const width = (w: Word): number => {
  const f = isArabic(w.text) ? ARAB : LATN;
  return measureText({ text: w.text, fontFamily: f.fontFamily, fontWeight: f.fontWeight, fontSize: f.fontSize }).width;
};

const lines = (ws: Word[]): number => {
  let n = 1;
  let x = 0;
  for (const u of units(ws)) {
    const ww = u.reduce((acc, w, k) => acc + width(w) + (k ? SUB.gap : 0), 0);
    if (x > 0 && x + SUB.gap + ww > SUB.width) {
      n += 1;
      x = ww;
    } else {
      x += (x > 0 ? SUB.gap : 0) + ww;
    }
  }
  return n;
};

export type Block = { words: Word[]; showMs: number; hideMs: number; rtl: boolean };

// sentences of at most 2 lines: cut at a sentence end, a 1.2 s+ silence, a script change (Arabic gets its own
// RTL block), or when a third line would be needed (a determiner at the cut moves on with the next word).
// Timing rule: a word is NEVER hidden while it is spoken - a card shows from just before its first word until
// its last word has ended; the screen is empty only in silences of 1.2 s+ and after the last sentence.
export const toBlocks = (words: Word[], breathAt: number | null, endMs: number): Block[] => {
  const groups: Word[][] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    const prev = words[i - 1];
    const cut =
      cur.length > 0 &&
      (SENT_END.test(prev.text) ||
        w.startMs - prev.endMs >= SUB.silenceMs ||
        isArabic(w.text) !== isArabic(prev.text) ||
        (breathAt !== null && prev.startMs < breathAt && w.startMs >= breathAt) ||
        lines([...cur, w]) > SUB.maxLines);
    if (cut) {
      const carry: Word[] = [];
      if (cur.length > 1 && isDet(cur[cur.length - 1]) && !SENT_END.test(prev.text)) carry.push(cur.pop() as Word);
      groups.push(cur);
      cur = carry;
    }
    cur.push(w);
  });
  if (cur.length) groups.push(cur);
  const blocks: Block[] = groups.map((g) => {
    let hl = 0; // at most 2 key words per sentence
    const ws = g.map((w) => {
      const keep = !!w.highlight && !isArabic(w.text) && hl < 2;
      hl += keep ? 1 : 0;
      return { ...w, highlight: keep };
    });
    return { words: ws, showMs: Math.max(0, g[0].startMs - SUB.leadMs), hideMs: 0, rtl: isArabic(g[0].text) };
  });
  blocks.forEach((b, i) => {
    const last = b.words[b.words.length - 1].endMs;
    const next = blocks[i + 1];
    if (next) next.showMs = Math.max(next.showMs, last + 60); // the card before keeps its last word to the end
    let hide = next ? next.showMs : Math.min(endMs, last + SUB.tailMs);
    if (next && next.words[0].startMs - last >= SUB.silenceMs) hide = last + SUB.tailMs; // real silence: empty
    b.hideMs = Math.max(b.showMs + 200, last + 60, hide);
  });
  return blocks;
};

// measureText is exact only once Inter / Amiri are loaded: the blocks are laid out after that
const useFontsReady = (): boolean => {
  const [ready, setReady] = useState(false);
  const [handle] = useState(() => delayRender("subtitle fonts"));
  useEffect(() => {
    const done = () => {
      setReady(true);
      continueRender(handle);
    };
    fontsReady.then(done, done);
  }, [handle]);
  return ready;
};

const SentenceView: React.FC<{ b: Block }> = ({ b }) => {
  const frame = useCurrentFrame(); // relative to the block's <Sequence>
  const { fps, durationInFrames } = useVideoConfig();
  const enter = interpolate(frame, [0, SUB.fade], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const exit = interpolate(frame, [durationInFrames - SUB.fade, durationInFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const f = b.rtl ? ARAB : LATN;
  return (
    <div
      style={{
        position: "absolute", top: SUB.top, left: (1080 - SUB.width) / 2, width: SUB.width,
        display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: SUB.gap, direction: b.rtl ? "rtl" : "ltr",
        opacity: enter * (1 - exit), transform: `translateY(${8 * (1 - enter) - 6 * exit}px)`,
        filter: exit > 0 ? `blur(${5 * exit}px)` : undefined,
        fontFamily: f.fontFamily, fontWeight: f.fontWeight, fontSize: f.fontSize,
        lineHeight: b.rtl ? 1.5 : SUB.lineHeight, textAlign: "center",
      }}
      lang={b.rtl ? "ar" : "uz"}
    >
      {units(b.words).map((u, ui) => (
        <span key={ui} style={{ whiteSpace: "nowrap", display: "inline-flex", columnGap: SUB.gap }}>
          {u.map((w, i) => <WordView key={i} w={w} b={b} frame={frame} fps={fps} />)}
        </span>
      ))}
    </div>
  );
};

const WordView: React.FC<{ w: Word; b: Block; frame: number; fps: number }> = ({ w, b, frame, fps }) => {
        const at = ((w.startMs - b.showMs) / 1000) * fps;
        const p = interpolate(frame, [at, at + SUB.fade], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const blur = SUB.blur * (1 - p);
        return (
          <span
            style={{
              whiteSpace: "nowrap",
              opacity: SUB.dim + (1 - SUB.dim) * p,
              filter: blur > 0.05 ? `blur(${blur.toFixed(2)}px)` : undefined,
              color: w.highlight ? interpolateColors(p, [0, 1], ["#FFFFFF", SUB.peach]) : "#FFFFFF",
              textShadow: w.highlight && p > 0.5 ? GLOW : SHADOW,
            }}
          >
            {w.text}
          </span>
        );
};

export const Subtitles: React.FC<{ words: Word[]; breathAt: number | null; endMs: number }> = ({ words, breathAt, endMs }) => {
  const ready = useFontsReady();
  const { fps } = useVideoConfig();
  const blocks = React.useMemo(() => (ready ? toBlocks(words, breathAt, endMs) : []), [ready, words, breathAt, endMs]);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {blocks.map((b, i) => {
        const from = Math.round((b.showMs / 1000) * fps);
        const dur = Math.max(SUB.fade * 2 + 1, Math.round((b.hideMs / 1000) * fps) - from);
        return (
          <SequenceAt key={i} from={from} dur={dur}>
            <SentenceView b={b} />
          </SequenceAt>
        );
      })}
    </AbsoluteFill>
  );
};

const SequenceAt: React.FC<{ from: number; dur: number; children: React.ReactNode }> = ({ from, dur, children }) => (
  <Sequence from={from} durationInFrames={dur} name="sentence" layout="none">
    {children}
  </Sequence>
);
